#!/usr/bin/env python3
"""deck.py - inspect/build editable PPTX decks from a JSON plan.
Usage:
  py -3 -B -X utf8 deck.py inspect FILE.pptx
  py -3 -B -X utf8 deck.py build plan.json OUTDIR
Plan paths are relative to the plan file. Needs python-pptx and Pillow.
"""
import hashlib, json, sys
from io import BytesIO
from pathlib import Path
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE, PP_PLACEHOLDER
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.opc.package import Part
from pptx.oxml.ns import qn
from pptx.parts.chart import ChartPart
from pptx.util import Emu, Inches, Pt

EMU = 914400
CHART_CT = "application/vnd.openxmlformats-officedocument.drawingml.chart+xml"
EMBEDDED_XLSX_TEMPLATE = "/ppt/embeddings/Microsoft_Excel_Worksheet%d.xlsx"
TITLE = {"TITLE", "CENTER_TITLE", "VERTICAL_TITLE"}
BODY = {"BODY", "OBJECT", "SUBTITLE", "VERTICAL_BODY", "VERTICAL_OBJECT"}
PH_NAMES = {}
for _n in dir(PP_PLACEHOLDER):
    if _n.isupper():
        try: PH_NAMES[int(getattr(PP_PLACEHOLDER, _n))] = _n
        except (TypeError, ValueError): pass
class BuildError(Exception): pass
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def inch(v): return None if v is None else round(int(v) / EMU, 3)
def as_int(v, d=0):
    try: return int(v or d)
    except (TypeError, ValueError): return d
def as_list(v): return [] if not v else (v if isinstance(v, list) else [v])
def ptype(sh):
    t = sh.placeholder_format.type
    if t is None: return None
    if getattr(t, "name", None): return t.name
    s = str(t).split(".")[-1].split("(")[0].strip()
    try: return PH_NAMES.get(int(t), s)
    except (TypeError, ValueError): return s
def shapes(container):
    for sh in container:
        yield sh
        if hasattr(sh, "shapes"): yield from shapes(sh.shapes)
def geo(sh): return {k: inch(getattr(sh, k, None)) for k in ("left", "top", "width", "height")}
def find_ph(slide, kinds):
    cand = [sh for sh in slide.placeholders if ptype(sh) in kinds]
    cand.sort(key=lambda sh: sh.placeholder_format.idx if sh.placeholder_format.idx is not None else 999)
    return cand[0] if cand else None
def set_lines(tf, lines):
    tf.clear()
    for i, line in enumerate(lines or [""]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = str(line)
def texts(slide):
    return [sh.text for sh in shapes(slide.shapes) if getattr(sh, "has_text_frame", False) and sh.text.strip()]
def actual_tb(slide):
    t, b = find_ph(slide, TITLE), find_ph(slide, BODY)
    title = t.text_frame.text if t is not None and t.has_text_frame else ""
    body = [p.text for p in b.text_frame.paragraphs if p.text.strip()] if b is not None and b.has_text_frame else []
    return title, body
def notes_of(slide): return slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ""
def strip_slides(prs):
    lst = prs.slides._sldIdLst
    for sid in list(lst):
        rid = sid.get(qn("r:id"))
        try: prs.part.drop_rel(rid)
        except KeyError: pass
        lst.remove(sid)
def resolve(base, value):
    if not value: return None
    p = Path(value)
    return p if p.is_absolute() else base / p
def add_box(slide, left, top, width, height):
    tb = slide.shapes.add_textbox(Emu(int(left)), Emu(int(top)), Emu(int(width)), Emu(int(height)))
    tb.text_frame.word_wrap = True
    return tb
def add_picture(slide, source, box):
    from PIL import Image
    is_stream = hasattr(source, "read")
    probe = BytesIO(source.read()) if is_stream else source
    with Image.open(probe) as im: iw, ih = im.size
    if is_stream: source.seek(0)
    target = source if is_stream else str(source)
    bw, bh = box[2:]
    scale = min(bw / iw, bh / ih)
    w, h = int(iw * scale), int(ih * scale)
    left, top = int(box[0] + (bw - w) / 2), int(box[1] + (bh - h) / 2)
    return slide.shapes.add_picture(target, Emu(left), Emu(top), Emu(w), Emu(h))
def _embedded_workbook_rel(chart_part):
    """Return the single embedded-workbook relationship of `chart_part`.

    Raises ValueError for linked/external/complex or ambiguous parts so the
    caller can report a clear partial instead of guessing or following links.
    """
    rels = list(chart_part.rels.values())
    external = [r for r in rels if r.is_external]
    if external:
        raise ValueError("chart part has external/linked relationship(s): %s"
                         % ", ".join(sorted({r.reltype for r in external})))
    other = [r for r in rels if r.reltype != RT.PACKAGE]
    if other:
        raise ValueError("chart part has unsupported relationship(s): %s"
                         % ", ".join(sorted({r.reltype for r in other})))
    pkg = [r for r in rels if r.reltype == RT.PACKAGE]
    if len(pkg) != 1:
        raise ValueError("chart part must have exactly one embedded workbook, found %d" % len(pkg))
    return pkg[0]
def copy_chart(slide, package, old_chart, box):
    """Copy native chart `old_chart` into `slide` as a new editable chart part.

    Reuses the original workbook bytes and chart XML, remapping relationship
    IDs onto new package parts. Returns (shape, info); raises ValueError on any
    unsupported part. The source package is never modified.
    """
    part = old_chart.chart.part
    if not isinstance(part, ChartPart):
        raise ValueError("source chart is not backed by a native chart part")
    if part.content_type != CHART_CT:
        raise ValueError("source chart part has unexpected content type %r" % part.content_type)
    wb_rel = _embedded_workbook_rel(part)
    ext = part._element.find(qn("c:externalData"))
    if ext is None:
        raise ValueError("chart XML has no c:externalData element")
    rid = ext.get(qn("r:id"))
    if not rid or rid != wb_rel.rId or wb_rel.is_external:
        raise ValueError("chart externalData does not reference its embedded workbook")
    old_wb = wb_rel.target_part
    if old_wb.content_type!="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" or not old_wb.blob.startswith(b"PK"):
        raise ValueError("source workbook is not an embedded XLSX")
    new_wb = Part.load(package.next_partname(EMBEDDED_XLSX_TEMPLATE),
                       old_wb.content_type, package, old_wb.blob)
    new_chart = ChartPart.load(package.next_partname(ChartPart.partname_template),
                               part.content_type, package, part.blob)
    new_rid = new_chart.relate_to(new_wb, RT.PACKAGE)
    new_ext = new_chart._element.find(qn("c:externalData"))
    if new_ext is None:
        raise ValueError("migrated chart XML lost c:externalData")
    new_ext.set(qn("r:id"), new_rid)
    chart_rid = slide.part.relate_to(new_chart, RT.CHART)
    frame = slide.shapes._add_chart_graphicFrame(chart_rid, int(box[0]), int(box[1]),
                                                 int(box[2]), int(box[3]))
    shape = slide.shapes._shape_factory(frame)
    info = {"source_chart_id": old_chart.shape_id,
            "chart_part": str(new_chart.partname), "workbook_part": str(new_wb.partname),
            "chart_sha256": hashlib.sha256(new_chart.blob).hexdigest(),
            "workbook_sha256": hashlib.sha256(new_wb.blob).hexdigest()}
    return shape, info
def notes_for(sp, mode, src=None, qa=None):
    parts = []
    if sp.get("notes"): parts.append(str(sp["notes"]))
    ev = as_list(sp.get("evidence"))
    if ev: parts.append("Evidence: " + "; ".join(map(str, ev)))
    if sp.get("limit"): parts.append("Limitations: " + str(sp["limit"]))
    if mode in ("new", "adapt"):
        if sp.get("takeaway"): parts.append("Takeaway: " + str(sp["takeaway"]))
        if sp.get("transition"): parts.append("Transition: " + str(sp["transition"]))
        for q in qa or []:
            line = "Q&A: " + str(q["question"]) + " | A: " + str(q["answer"])
            if q.get("ref") not in (None, ""): line += " | Ref: " + str(q["ref"])
            parts.append(line)
    if mode == "adapt" and src: parts.append("Source: slide %s" % src)
    seen, out = set(), []
    for p in parts:
        if p not in seen: seen.add(p); out.append(p)
    return "\n".join(out)
def overflow(slide, sw, sh):
    bad = []
    for s in shapes(slide.shapes):
        if any(v is None for v in (s.left, s.top, s.width, s.height)): continue
        if s.left < 0 or s.top < 0 or s.left + s.width > sw + 1000 or s.top + s.height > sh + 1000:
            bad.append(s.name)
    return bad
def overlap(a, b):
    if a is None or b is None or any(v is None for x in (a, b) for v in (x.left, x.top, x.width, x.height)):
        return False
    return not (a.left + a.width <= b.left or b.left + b.width <= a.left or
                a.top + a.height <= b.top or b.top + b.height <= a.top)
def layout_idx(prs, slide):
    for i, lay in enumerate(slide.slide_layout.slide_master.slide_layouts):
        if lay.part is slide.slide_layout.part: return i
    return None

def body_fig_overlap(slide):
    pic = next((s for s in slide.shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE), None)
    return any(overlap(t,pic) for t in slide.shapes if t.has_text_frame and t.text.strip() and t.is_placeholder and ptype(t) in BODY)
def page_record(prs, slide, index, seconds, sp=None, old=None):
    title, body = actual_tb(slide)
    if sp:
        title = title or str(sp.get("title") or "")
        if not body and isinstance(sp.get("body"), list):
            body = [str(x) for x in sp["body"] if str(x).strip()]
    rec = {"master":str(slide.slide_layout.slide_master.part.partname),"output_index": index, "slide_id": slide.slide_id, "layout_index": layout_idx(prs, slide),
           "layout": slide.slide_layout.name, "title": title, "body": body, "all_texts": texts(slide),
           "notes": notes_of(slide), "seconds": seconds,
           "source_slide": sp.get("source_slide") if sp else None,
           "evidence": as_list((sp or {}).get("evidence")), "limit": (sp or {}).get("limit") or "",
           "deviations": [], "overflow": overflow(slide, int(prs.slide_width), int(prs.slide_height)),
           "body_figure_overlap": body_fig_overlap(slide)}
    if old is not None:
        new = [title] + body
        rec.update(old_texts=old, content_differences={
            "added": [x for x in new if x and x not in old],
            "removed": [x for x in old if x and x not in new]})
    return rec
def cmd_inspect(path):
    prs = Presentation(path)
    out = {"file": str(Path(path)), "sha256": sha(path), "slide_width_in": inch(prs.slide_width),
           "slide_height_in": inch(prs.slide_height), "layouts": [], "slides": []}
    for mi,master in enumerate(prs.slide_masters):
        for i, lay in enumerate(master.slide_layouts):
            phs = [{"idx": sh.placeholder_format.idx, "type": ptype(sh), "name": sh.name, **geo(sh)}
                   for sh in lay.placeholders]
            phs.sort(key=lambda p: (p["idx"] is None, p["idx"]))
            out["layouts"].append({"index": i, "master_index":mi, "master":str(master.part.partname), "part":str(lay.part.partname), "name": lay.name, "placeholders": phs})
    for i, s in enumerate(prs.slides):
        out["slides"].append({"index": i + 1, "slide_id": s.slide_id, "layout_index": layout_idx(prs, s),"master":str(s.slide_layout.slide_master.part.partname),
                              "layout": s.slide_layout.name, "texts": texts(s), "notes": notes_of(s),
                              "shapes": [sh.name for sh in shapes(s.shapes)],"objects":[dict(id=sh.shape_id,name=sh.name,kind=str(sh.shape_type),text=sh.text if sh.has_text_frame else None,chart=sh.has_chart,**geo(sh)) for sh in shapes(s.shapes)]})
    print(json.dumps(out, ensure_ascii=False, indent=2))
def build_pages(prs, slides, mode, base_dir, old, reasons, missing, src_prs=None):
    sw, sh = int(prs.slide_width), int(prs.slide_height)
    pages = []
    for i, sp in enumerate(slides):
        dev, li, src = [], sp.get("layout"), sp.get("source_slide")
        mi=sp.get("master_index",0)
        if type(mi)!=int or not 0<=mi<len(prs.slide_masters):
            reasons.append(f"Slide {i+1}: invalid master index {mi}");continue
        layouts=prs.slide_masters[mi].slide_layouts
        if type(li)!=int or not 0<=li<len(layouts):
            reasons.append("slide %d: invalid layout index %r" % (i + 1, li)); continue
        if mode == "adapt" and (type(src) is not int or not (1 <= src <= len(old))):
            reasons.append("slide %d: adapt needs a valid source_slide" % (i + 1)); continue
        slide = prs.slides.add_slide(layouts[li])
        title, body = str(sp.get("title") or ""), sp.get("body") or []
        if not isinstance(body, list): body, dev = [str(body)], dev + ["body was not a list; wrapped as one paragraph"]
        tph, bph = find_ph(slide, TITLE), find_ph(slide, BODY)
        slots={p.placeholder_format.idx:p for p in slide.placeholders}
        def bind(key, accepted, default):
            idx=sp.get(key)
            if idx is None:return default
            if type(idx) is not int or idx not in slots or ptype(slots[idx]) not in accepted:
                raise BuildError(f"Slide {i+1}: unavailable or incompatible {key}={idx!r}, inspect target layout {li}")
            return slots[idx]
        tph=bind("title_idx",TITLE,tph)
        bph=bind("body_idx",BODY,bph)
        if tph is not None: set_lines(tph.text_frame, [title])
        else:
            add_box(slide, Inches(0.6), Inches(0.3), sw - Inches(1.2), Inches(0.9)).text_frame.text = title
            dev.append("title placeholder missing; added text box")
        body_left, body_top, body_w, body_h = Inches(0.6), Inches(1.35), sw - Inches(1.2), sh - Inches(1.85)
        if tph is not None and tph.top is not None and tph.height is not None: body_top=max(body_top,tph.top+tph.height+Inches(0.09))
        fig, fig_path = None, resolve(base_dir, sp.get("figure"))
        sid=sp.get('source_picture_id');cid=sp.get('source_chart_id')
        migrating=sid is not None or cid is not None
        if sum((sid is not None,cid is not None,bool(sp.get("chart")),bool(sp.get("figure"))))>1:
            raise BuildError("Choose exactly one source for a slot.")
        if migrating and mode!="adapt":raise BuildError("Source media migration requires adapt mode")
        fig_info=None
        if sp.get("figure") and (fig_path is None or not fig_path.exists()):
            msg = "slide %d: missing figure %s" % (i + 1, sp.get("figure"))
            reasons.append(msg); missing.append(msg); dev.append(msg)
        elif fig_path is not None or sp.get('chart') or migrating:
            if fig_path is not None and sp.get('chart'): raise BuildError('Use separate slots for a chart and source image')
            # Use a real second content/picture slot where possible. Split only within a single usable body.
            available=[p for p in slots.values() if p is not bph and p._element is not getattr(bph,'_element',None)
                       and ptype(p) in {'PICTURE','OBJECT','BODY'} and p.width and p.height]
            right=bind("figure_idx",{"PICTURE","OBJECT","BODY","CHART"},None)
            if right is not None:
                if right._element is getattr(bph,'_element',None) or not right.width or not right.height or (bph is not None and overlap(right,bph)):
                    raise BuildError(f"Slide {i+1}: reserved figure_idx overlaps text or lacks size")
                if (ptype(right)=='CHART' and not (cid is not None or sp.get('chart'))) or (ptype(right)=='PICTURE' and (cid is not None or sp.get('chart'))):
                    raise BuildError(f"Slide {i+1}: image/chart type conflicts with figure_idx")
            else:
                right=next((p for p in available if bph is None or not overlap(p,bph)),None)
            if bph is not None and bph.width and bph.height:
                body_left,body_top,body_w,body_h=(bph.left,bph.top,bph.width,bph.height)
            c_space=Inches(.65 if sp.get("caption") else .04)
            if right is not None:
                box=(right.left,right.top,right.width,right.height-c_space)
            else:
                portion=float(sp.get("text_fraction",.42))
                if not .2<=portion<=.8: raise BuildError("text_fraction must be within 0.2–0.8")
                full=body_w
                body_w=int(full*portion)
                box=(int(body_left+body_w+Inches(.18)),int(body_top),int(full-body_w-Inches(.18)),int(body_h-c_space))
                dev.append("Used a split within the content bounds; review footer and gutters")
            if min(box[2:])<=0: raise BuildError("Insufficient space for paper panel and caption")
            try:
                import native
                if migrating:
                    selector=cid if cid is not None else sid
                    source_obj,=[o for o in src_prs.slides[src-1].shapes if o.shape_id==selector]
                    if cid is not None:
                        if not source_obj.has_chart:raise ValueError('Original shape is not a native chart')
                        fig,fig_info=copy_chart(slide,prs.part.package,source_obj,box)
                    else:
                        from panel import migrate
                        fig,fig_info=migrate(slide,source_obj,box)
                else:
                    fig=native.place(slide,box,sp['chart']) if sp.get('chart') else add_picture(slide,fig_path,box)
                fig.name='Source panel '+str(i+1)
                if right is not None:
                    import copy
                    ph=right._element.find('.//'+qn('p:ph'))
                    meta=fig._element.find('.//'+qn('p:nvPr'))
                    if ph is not None and meta is not None:
                        meta.append(copy.deepcopy(ph))
                        right._element.getparent().remove(right._element)
                    else:dev.append('Panel is positioned on an existing slot. Inspect native placeholder link.')

            except Exception as e:
                msg = "slide %d: cannot place figure: %s" % (i + 1, e); reasons.append(msg); dev.append(msg)
        if bph is not None:
            if fig is not None:
                bph.left, bph.top, bph.width, bph.height = int(body_left), int(body_top), int(body_w), int(body_h)
            set_lines(bph.text_frame, body)
        elif body:
            add_box(slide, body_left, body_top, body_w, body_h).text_frame.text = "\n".join(map(str, body))
            dev.append("body placeholder missing; added text box")
        if sp.get("caption"):
            if fig is None: dev.append("caption supplied without a placed figure")
            else:
                top = int(fig.top + fig.height + Inches(0.05))
                cap=add_box(slide, int(box[0]), top, int(box[2]), Inches(.55))
                cap.name="Source caption "+str(i+1)
                cap.text_frame.word_wrap=True
                cap.text_frame.text=str(sp["caption"])
                cap.text_frame.paragraphs[0].font.size=Pt(float(sp.get("caption_pt",13)))
                fig.name="Source panel "+str(i+1)
        if sp.get("footer_text") or sp.get("page_number"):
            import consistency
            consistency.footer(slide,sp,i+1,dev)
        nt = notes_for(sp, mode, src)
        if nt: slide.notes_slide.notes_text_frame.text = nt
        pages.append({"slide": slide, "plan": sp, "seconds": as_int(sp.get("seconds")), "dev": dev,"figure":fig_info})
    return pages
def apply_replacements(slide, rules, dev, changes, slide_no, patch_names):
    if not isinstance(rules, list):
        dev.append("replacements is not a list"); return
    seen = set()
    for k, r in enumerate(rules, 1):
        tag = "replacement %d" % k
        if not isinstance(r, dict):
            dev.append(tag + " is not an object"); continue
        sid, before, after = r.get("shape_id"), r.get("before"), r.get("after")
        if sid is None or before is None or after is None:
            dev.append(tag + " needs shape_id, before and after"); continue
        if isinstance(sid, bool) or not isinstance(sid, int):
            dev.append(tag + ": shape_id must be an integer"); continue
        if not isinstance(before, str) or not before:
            dev.append(tag + ": before must be a non-empty string"); continue
        if not isinstance(after, str) or any(c in after for c in "\r\n\v"):
            dev.append(tag + ": after must be a single-line string"); continue
        key = (sid, before)
        if key in seen:
            dev.append(tag + ": duplicate shape_id/before selector %r" % before); continue
        seen.add(key)
        found = [s for s in slide.shapes if getattr(s, "shape_id", None) == sid]
        if not found:
            dev.append(tag + ": no top-level shape with id %d" % sid); continue
        if len(found) > 1:
            dev.append(tag + ": shape id %d is ambiguous (%d matches)" % (sid, len(found))); continue
        sh = found[0]
        if not getattr(sh, "has_text_frame", False):
            dev.append(tag + ": shape id %d has no text frame" % sid); continue
        if sh.name in patch_names:
            dev.append(tag + ": conflicts with named patch on %s; edit that shape with one method only" % sh.name); continue
        from runpatch import replace_in_frame
        try:
            change=replace_in_frame(sh.text_frame,before,after)
            if not change['touched']:dev.append(tag+' has no effect')
            else:changes.append(dict(slide=slide_no,shape_id=sid,name=sh.name,**change))
        except ValueError as exc:dev.append(tag+' shape '+str(sid)+' '+str(exc))

def build_edit(prs, slides, audit):
    mapping = {}
    for j, sp in enumerate(slides):
        if not isinstance(sp, dict):
            audit["reasons"].append("edit slide %d is not an object" % (j + 1)); continue
        idx = sp.get("source_slide", j + 1)
        if not isinstance(idx, int) or isinstance(idx, bool) or not (1 <= idx <= len(prs.slides)):
            audit["reasons"].append("edit slide %d: invalid source_slide %r" % (j + 1, idx))
        elif idx in mapping: audit["reasons"].append("edit slide %d: duplicate source_slide %d" % (j + 1, idx))
        else: mapping[idx] = sp
    for i, slide in enumerate(prs.slides):
        sp, dev = mapping.get(i + 1), []
        if sp is not None:
            patch = sp.get("patch")
            if patch is not None and not isinstance(patch, dict): dev.append("patch is not an object")
            for name, value in ((patch or {}).items() if isinstance(patch, dict) else []):
                found = [x for x in shapes(slide.shapes) if x.name == name]
                if not found: dev.append("patch target not found: %s" % name)
                elif len(found) > 1: dev.append("patch target ambiguous (%d matches): %s" % (len(found), name))
                elif not getattr(found[0], "has_text_frame", False): dev.append("patch target has no text frame: %s" % name)
                else:
                    tf=found[0].text_frame
                    before=tf.text
                    if len(tf.paragraphs)==1 and len(tf.paragraphs[0].runs)==1:
                        tf.paragraphs[0].runs[0].text=str(value)
                    elif len(tf.paragraphs)==1 and not tf.paragraphs[0].runs:
                        tf.text=str(value)
                    else:
                        dev.append("multiple formatted runs in "+name+" — review manually")
                        continue
                    audit.setdefault("changes",[]).append(dict(slide=i+1,name=name,before=before,after=tf.text))
            if sp.get("replacements") is not None:
                names = set(patch) if isinstance(patch, dict) else set()
                apply_replacements(slide, sp.get("replacements"), dev, audit.setdefault("changes", []), i + 1, names)
            nt = notes_for(sp, "edit") if sp.get("notes") else ""
            if nt: slide.notes_slide.notes_text_frame.text = nt
            if sp.get("chart"):
                import revise
                try:revise.replace_chart(slide,sp,audit.setdefault("changes",[]),i+1)
                except Exception as exc:dev.append("chart correction: "+str(exc))
        rec = page_record(prs, slide, i + 1, as_int((sp or {}).get("seconds")), sp)
        if sp is not None and rec["source_slide"] is None: rec["source_slide"] = i + 1
        rec["deviations"] = dev
        audit["slides"].append(rec)
        audit["reasons"].extend("slide %d: %s" % (i + 1, d) for d in dev)
    audit["time_seconds"]["slide_total"] = sum(as_int((sp or {}).get("seconds")) for sp in slides if not sp.get("backup"))
def cmd_build(plan_path, outdir):
    plan_path, outdir = Path(plan_path), Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    out_file = outdir / "presentation.pptx"
    audit_path, audit = outdir / "deck-audit.json", {
        "status": "partial", "plan": str(plan_path), "output": str(out_file), "reasons": [],
        "deviations": [], "missing_inputs": [], "slides": [], "reopen_ok": False}
    try:
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        mode, slides = plan.get("mode"), plan.get("slides")
        if mode not in ("new", "edit", "adapt"): raise BuildError("mode must be new, edit or adapt")
        if not isinstance(slides, list) or not slides: raise BuildError("plan.slides must be a list")
        base_dir = plan_path.parent
        tpl, src = resolve(base_dir, plan.get("template")), resolve(base_dir, plan.get("source"))
        if mode == "adapt" and tpl is None: raise BuildError("adapt requires actual template")
        for label, p in (("template", tpl), ("source", src)):
            if p is not None and not p.exists(): raise BuildError("%s not found: %s" % (label, p))
        if mode in ("edit", "adapt") and src is None: raise BuildError("%s mode requires an existing source deck" % mode)
        audit.update({"mode": mode, "slide_count": {"planned": plan.get("count"), "slides": len(slides)},
                      "time_seconds": {"planned": plan.get("seconds"), "slide_total": 0}})
        if plan.get("count") is not None and plan["count"] != len(slides):
            audit["reasons"].append("plan.count %r != %d slide entries" % (plan["count"], len(slides)))
        base = src if mode == "edit" else (tpl or src)
        for p in (base, src, tpl):
            if p is not None and (out_file.resolve()==p.resolve() or (out_file.exists() and out_file.samefile(p))):
                raise BuildError("output would overwrite input: %s" % p)
        if base is None:
            prs = Presentation(); audit["deviations"].append("no template supplied; python-pptx default used")
        else: prs = Presentation(str(base))
        audit["plan_sha256"]=sha(plan_path)
        audit["sources"] = {"base": {"path": None if base is None else str(base),
                                     "sha256": None if base is None else sha(base), "unchanged": True}}
        if src is not None and src != base:
            audit["sources"]["source"] = {"path": str(src), "sha256": sha(src), "unchanged": True}
        if mode == "edit": build_edit(prs, slides, audit)
        else:
            src_prs = Presentation(str(src)) if mode == "adapt" else None
            old = [texts(s) for s in src_prs.slides] if src_prs is not None else []
            strip_slides(prs)
            pages = build_pages(prs, slides, mode, base_dir, old, audit["reasons"], audit["missing_inputs"], src_prs)
            total = 0
            for i, p in enumerate(pages):
                old_texts = old[p["plan"]["source_slide"] - 1] if mode == "adapt" else None
                rec = page_record(prs, p["slide"], i + 1, p["seconds"], p["plan"], old_texts)
                rec["deviations"] = p["dev"]
                if p.get("figure"): rec["figure"] = p["figure"]
                audit["slides"].append(rec); total += 0 if p["plan"].get("backup") else p["seconds"]
            audit["time_seconds"]["slide_total"] = total
            if plan.get("seconds") is not None and plan["seconds"] != total:
                audit["deviations"].append("planned seconds %r != slide total %d" % (plan["seconds"], total))
        if plan.get("seconds") is not None and audit["time_seconds"]["slide_total"]!=plan["seconds"]:
            audit["reasons"].append("time budget mismatch")
        if mode=="adapt":
            unmapped=sorted(set(range(1,len(old)+1))-{r["source_slide"] for r in audit["slides"]})
            audit["unmapped_source_slides"]=unmapped
            if unmapped and not plan.get("omission_reasons"):audit["reasons"].append("Explain missing source pages")
        for r in audit["slides"]:
            for k in ("notes","evidence","seconds"):
                if not r.get(k) or (k=="seconds" and r[k]<1):audit["reasons"].append("Check %s of page %s"%(k,r["output_index"]))
            if r["overflow"] or r["body_figure_overlap"]:audit["reasons"].append("Check slide %s geometry"%r["output_index"])
        prs.save(str(out_file))
        for item in audit["sources"].values():
            if item["path"] and sha(item["path"]) != item["sha256"]:
                item["unchanged"] = False; audit["reasons"].append("input bytes changed during build: %s" % item["path"])
        try:
            chk = Presentation(str(out_file))
            audit["reopen_ok"] = True; audit["slide_count"]["output"] = len(chk.slides)
            if plan.get("count") is not None and plan["count"] != len(chk.slides):
                audit["reasons"].append("output slide count %d != planned %r" % (len(chk.slides), plan["count"]))
            if mode != "edit" and len(chk.slides) != len(slides):
                audit["reasons"].append("output slide count %d != %d plan entries" % (len(chk.slides), len(slides)))
        except Exception as e: audit["reasons"].append("reopen failed: %s" % e)
        if not audit["reasons"] and not audit["missing_inputs"]: audit["status"] = "ok"
    except Exception as e: audit["reasons"].append(str(e))
    audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status": audit["status"], "audit": str(audit_path), "reasons": audit["reasons"]},
                     ensure_ascii=False, indent=2))
    return 0 if audit["status"] == "ok" else 1
def main(argv):
    if len(argv) < 3 or argv[1] not in ("inspect", "build"):
        print(__doc__); return 2
    if argv[1] == "inspect":
        try: cmd_inspect(argv[2]); return 0
        except Exception as e:
            print(json.dumps({"error": str(e)}, ensure_ascii=False, indent=2)); return 1
    if len(argv) < 4: print(__doc__); return 2
    return cmd_build(argv[2], argv[3])


if __name__ == "__main__": sys.exit(main(sys.argv))
