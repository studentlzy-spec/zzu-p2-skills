#!/usr/bin/env python3
"""Safe editable-SVG delivery: apply text/attr edits, keep SVG, export PNG and PDF."""
import argparse, hashlib, io, json, os, re, sys
from pathlib import Path
from lxml import etree

class DeliverError(Exception): pass

TEXT_TAGS = {"text", "tspan", "textPath", "title", "desc"}
BAD_ATTRS = {"src", "action", "formaction", "xml:base", "base"}
CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
URL = re.compile(r"""url\(\s*(['"]?)#[A-Za-z_][\w:.-]*\1\s*\)""", re.I)
# Local reference target inside url(...) values, optionally quoted with " or '.
REF_RE = re.compile(r"url\(\s*(['\"]?)\s*#([^)\"'\s]+)\s*\1\s*\)", re.I)


def fail(msg): raise DeliverError(msg)
def local(name): return name.rsplit("}", 1)[-1] if isinstance(name, str) else ""


def unsafe_value(value):
    s = str(value); low = s.lower()
    if CTRL.search(s):
        return True
    if any(x in low for x in ("javascript:", "vbscript:", "expression(", "@import", "<", ">")):
        return True
    return "url(" in low and "url(" in URL.sub("", low)


def parse(raw):
    try:
        return etree.parse(io.BytesIO(raw), etree.XMLParser(remove_comments=False, remove_pis=False,
            resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False, recover=False))
    except etree.XMLSyntaxError as exc:
        fail("invalid SVG XML: %s" % exc)


def validate_tree(root):
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        tag = local(el.tag)
        if tag in {"script", "foreignObject", "a"}:
            fail("refusing unsafe SVG element <%s>" % tag)
        for key, val in el.attrib.items():
            kn = local(key).lower()
            if kn.startswith("on") or kn in BAD_ATTRS:
                fail("refusing unsafe SVG attribute %s" % local(key))
            if kn == "href" and not str(val).strip().startswith("#"):
                fail("refusing external SVG link")
            if unsafe_value(val):
                fail("refusing unsafe SVG value")
        if tag == "style" and el.text and unsafe_value(el.text):
            fail("refusing unsafe SVG stylesheet")


def attr_value(name, value):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]*", name):
        fail("unsafe attribute name: %r" % (name,))
    low = name.lower()
    if low.startswith("on") or low in BAD_ATTRS or low in {"href", "id"} or low.startswith("xmlns"):
        fail("refusing attribute %s" % name)
    if value is None or isinstance(value, (dict, list)):
        fail("attribute %s needs a scalar string value" % name)
    text = str(value)
    if unsafe_value(text):
        fail("refusing unsafe value for attribute %s" % name)
    return text


def prepare_edits(root, changes):
    if not isinstance(changes, list):
        fail("changes JSON must be a list")
    prepared, seen = [], set()
    for item in changes:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            fail("each change needs a string id")
        cid = item["id"]
        if cid in seen:
            fail("duplicate change target: %s" % cid)
        seen.add(cid); found = root.xpath("//*[@id=$x]", x=cid)
        if len(found) != 1:
            fail("target id must be unique and present: %s" % cid)
        el = found[0]; edits = {}
        if "text" in item:
            if local(el.tag) not in TEXT_TAGS or len(el):
                fail("refusing unsafe/nested text target: %s" % cid)
            if not isinstance(item["text"], str) or CTRL.search(item["text"]):
                fail("unsafe text for %s" % cid)
            edits["text"] = item["text"]
        if "attrs" in item:
            if not isinstance(item["attrs"], dict):
                fail("attrs for %s must be an object" % cid)
            edits["attrs"] = {k: attr_value(k, v) for k, v in item["attrs"].items()}
        if not edits:
            fail("change %s has no text or attrs" % cid)
        prepared.append((cid, el, edits))
    log = []
    for cid, el, edits in prepared:
        before, after = {}, {}
        if "text" in edits:
            before["text"] = el.text
            after["text"] = edits["text"]
            el.text = edits["text"]
        for key, val in edits.get("attrs", {}).items():
            before[key] = el.get(key)  # None when the attribute was previously absent
            after[key] = val
            el.set(key, val)
        log.append({"id": cid, "before": before, "after": after})
    return [cid for cid, _, _ in prepared], log


def collect_ids(root):
    counts, empty = {}, []
    for el in root.iter():
        if not isinstance(el.tag, str) or "id" not in el.attrib:
            continue
        value = el.attrib["id"]
        if not value.strip():
            empty.append(el)
        else:
            counts[value] = counts.get(value, 0) + 1
    return counts, empty


def element_owner(el):
    eid = el.get("id")
    if eid:
        return eid
    parts, cur = [], el
    while cur is not None and isinstance(cur.tag, str):
        tag = local(cur.tag); parent = cur.getparent()
        if parent is None:
            index = 1
        else:
            siblings = [c for c in parent if isinstance(c.tag, str) and local(c.tag) == tag]
            index = siblings.index(cur) + 1
        parts.append("%s[%d]" % (tag, index)); cur = parent
    return "/" + "/".join(reversed(parts))


def validate_references(root):
    counts, empty = collect_ids(root)
    refs = []
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        for key, val in el.attrib.items():
            name = local(key); text = str(val)
            if name == "href":
                target = text.strip()
                if target.startswith("#"):
                    refs.append((el, name, target))
            for m in REF_RE.finditer(text):
                refs.append((el, name, "#" + m.group(2)))
        if local(el.tag) == "style" and el.text:
            for m in REF_RE.finditer(el.text):
                refs.append((el, "style", "#" + m.group(2)))
    items, issues, resolved = [], [], True
    for el, name, target in refs:
        tid = target[1:]
        if tid not in counts:
            state = "missing"
        elif counts[tid] > 1:
            state = "ambiguous"
        else:
            state = "ok"
        if state != "ok":
            resolved = False
            issues.append({"owner": element_owner(el), "attribute": name, "target": target, "reason": state})
        items.append({"owner": element_owner(el), "attribute": name, "target": target, "state": state, "resolved": state == "ok"})
    for eid, count in sorted(counts.items()):
        if count > 1:
            resolved = False
            issues.append({"owner": eid, "attribute": "id", "reason": "duplicate", "count": count})
    for el in empty:
        resolved = False
        issues.append({"owner": element_owner(el), "attribute": "id", "reason": "empty"})
    return {"resolved": resolved, "items": items}, issues


def length_px(value):
    if not isinstance(value, str):
        return None
    m = re.fullmatch(r"\s*([0-9]*\.?[0-9]+(?:[eE][-+]?\d+)?)\s*([a-zA-Z]*)\s*", value)
    if not m: return None
    unit = (m.group(2) or "px").lower()
    factors = {"": 1, "px": 1, "in": 96, "mm": 96 / 25.4, "cm": 96 / 2.54, "pt": 96 / 72, "pc": 16}
    return float(m.group(1)) * factors[unit] if unit in factors else None


def dimensions(root):
    w, h = length_px(root.get("width")), length_px(root.get("height"))
    vb = re.split(r"[,\s]+", root.get("viewBox", "").strip()); vw = vh = None
    if len(vb) == 4:
        try: vw, vh = float(vb[2]), float(vb[3])
        except ValueError: pass
    if (not w or w <= 0) and (not h or h <= 0) and vw and vh and vw > 0 and vh > 0:
        w, h = vw, vh
    elif (not h or h <= 0) and w and vw and vh and vw > 0:
        h = w * vh / vw
    elif (not w or w <= 0) and h and vw and vh and vh > 0:
        w = h * vw / vh
    if not w or not h or w <= 0 or h <= 0:
        fail("cannot determine positive SVG width/height or viewBox")
    return w, h


def collect_fonts(root):
    found = set()
    for el in root.iter():
        for key, val in el.attrib.items():
            if local(key).lower() == "font-family": found.add(str(val).strip())
            for m in re.finditer(r"font-family\s*:\s*([^;]+)", str(val), re.I):
                found.add(m.group(1).strip())
        if isinstance(el.tag, str) and local(el.tag) == "style" and el.text:
            for m in re.finditer(r"font-family\s*:\s*([^;]+)", el.text, re.I):
                found.add(m.group(1).strip())
    return sorted(x for x in found if x)


def write_bytes(path, data):
    tmp = path.with_name(path.name + ".tmp-%d" % os.getpid())
    try:
        tmp.write_bytes(data); os.replace(tmp, path)
    finally:
        if tmp.exists(): tmp.unlink()


def fallback_bytes(svg_bytes):
    """Make supported wire patterns explicit for limited SVG readers. Keep the editable master intact."""
    import math
    doc=parse(svg_bytes)
    for line in doc.xpath("//*[local-name()='polyline'][@stroke-dasharray]"):
        if not line.get('id','').endswith('-wire'):continue
        coords=[float(v) for v in re.split(r'[ ,]+',line.get('points').strip())]
        pts=list(zip(coords[::2],coords[1::2]))
        g=etree.Element('{http://www.w3.org/2000/svg}g')
        for key in ('stroke','stroke-width','opacity','transform'):
            if line.get(key):g.set(key,line.get(key))
        code=line.get('stroke-dasharray')
        if code not in ('8 5','10 3 2 3','3 4'):continue
        lengths=list(map(float,code.split()))
        idx=0
        left=lengths[idx]
        fragments=0
        for (x,y),(u,v) in zip(pts,pts[1:]):
            length=math.hypot(u-x,v-y)
            t=0.
            while t<length-1e-8:
                ink=idx%2==0
                end=min(length,t+left)
                fragments+=1
                if fragments>50000:raise ValueError('Check polyline size before conversion')
                if ink:
                    etree.SubElement(g,'{http://www.w3.org/2000/svg}line',x1=str(x+(u-x)*t/length),x2=str(x+(u-x)*end/length),
                                     y1=str(y+(v-y)*t/length),y2=str(y+(v-y)*end/length))
                left-=end-t
                if left<=1e-7:
                    idx=(idx+1)%len(lengths)
                    left=lengths[idx]
                t=end
        line.getparent().replace(line,g)
    return etree.tostring(doc,encoding='utf8')

def export(svg_bytes, out_svg, png_w, png_h, pt_w, pt_h, dpi, issues, notes):
    png, pdf = out_svg.with_suffix(".png"), out_svg.with_suffix(".pdf")
    try:
        import fitz
        from PIL import Image
        try:
            import cairosvg
            # Keep the physical canvas. CairoSVG accepts CSS pixels rather than PDF points.
            data=cairosvg.svg2pdf(bytestring=svg_bytes,dpi=96,output_width=pt_w*96/72,output_height=pt_h*96/72)
            engine="CairoSVG"
        except (ImportError,OSError,ValueError,RuntimeError):
            engine="PyMuPDF"
            with fitz.open(stream=fallback_bytes(svg_bytes),filetype="svg") as source:
                original=source.convert_to_pdf()
            with fitz.open(stream=original,filetype="pdf") as old, fitz.open() as new:
                page=new.new_page(width=pt_w,height=pt_h)
                page.show_pdf_page(page.rect,old,0,keep_proportion=True)
                data=new.tobytes(garbage=4,deflate=True)
        with fitz.open(stream=data,filetype="pdf") as doc:
            if len(doc)!=1:raise ValueError("not a single-page PDF")
            page=doc[0]
            mat=fitz.Matrix(png_w/page.rect.width,png_h/page.rect.height)
            pix=page.get_pixmap(matrix=mat,alpha=False)
            if pix.is_unicolor:issues.append("Preview has a single color. Inspect SVG support.")
            im=Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
            if abs(im.width-png_w)>1 or abs(im.height-png_h)>1:raise ValueError("raster size mismatch")
            if im.size!=(png_w,png_h): im=im.resize((png_w,png_h))
            buf=io.BytesIO()
            im.save(buf,format="PNG",dpi=(dpi,dpi))
            write_bytes(pdf,data)
            write_bytes(png,buf.getvalue())
            notes.append(engine+" vector export. Inspect glyphs, clipping, colors and fonts in both previews.")
        return png,pdf
    except Exception as exc:
        issues.append("Preview failure: "+str(exc))
        return None,None


def check_exports(png, pdf, png_w, png_h, pt_w, pt_h, dpi, notes, issues):
    png_info = pdf_info = None
    if png and png.exists():
        try:
            from PIL import Image
            with Image.open(png) as im:
                png_info = {"pixels": list(im.size), "dpi": list(im.info.get("dpi", []))}
                if im.size != (png_w, png_h): issues.append("final PNG pixels differ from target")
                got = im.info.get("dpi")
                if not got or max(abs(float(got[0]) - dpi), abs(float(got[1]) - dpi)) > 0.6:
                    issues.append("PNG density metadata does not match --dpi")
        except Exception as exc: issues.append("PNG verification failed: %s" % exc)
    if pdf and pdf.exists():
        try:
            import fitz
            doc = fitz.open(str(pdf)); pdf_info = {"pages": doc.page_count, "pt": []}
            if doc.page_count != 1: issues.append("PDF must have exactly one page")
            else:
                r = doc[0].rect; pdf_info["pt"] = [round(r.width, 3), round(r.height, 3)]
                if abs(r.width - pt_w) > 0.51 or abs(r.height - pt_h) > 0.51:
                    issues.append("PDF page size differs from target")
            doc.close()
        except ImportError: notes.append("PyMuPDF unavailable; PDF page geometry was not verified")
        except Exception as exc: issues.append("PDF verification failed: %s" % exc)
    return png_info, pdf_info


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source"); ap.add_argument("outdir"); ap.add_argument("--dpi", type=int, default=96)
    ap.add_argument("--edits"); ap.add_argument("--stem"); args = ap.parse_args(argv)
    try:
        if args.dpi < 1 or args.dpi > 2400: fail("--dpi must be between 1 and 2400")
        source = Path(args.source); stem = args.stem or source.stem
        if not source.is_file(): fail("source SVG not found: %s" % source)
        if stem in {"", ".", ".."} or Path(stem).name != stem: fail("invalid --stem")
        outdir = Path(args.outdir); out_svg = outdir / (stem + ".svg")
        targets = [out_svg, outdir / (stem + ".png"), outdir / (stem + ".pdf"), outdir / (stem + ".audit.json")]
        if any(t.resolve()==source.resolve() or (t.exists() and t.samefile(source)) for t in targets): fail("output would overwrite the source SVG")
        raw = source.read_bytes()
        if b"<!ENTITY" in raw.upper() or b"<?XML-STYLESHEET" in raw.upper():
            fail("refusing entity declarations or stylesheet processing instructions")
        tree = parse(raw); validate_tree(tree.getroot())
        if local(tree.getroot().tag)!="svg": fail("SVG root required")
        try: changes = json.loads(Path(args.edits).read_text(encoding="utf-8")) if args.edits else []
        except Exception as exc: fail("cannot read changes JSON: %s" % exc)
        applied, change_log = prepare_edits(tree.getroot(), changes)
        width_px, height_px = dimensions(tree.getroot())
        png_w, png_h = round(width_px * args.dpi / 96), round(height_px * args.dpi / 96)
        pt_w, pt_h = width_px * 72 / 96, height_px * 72 / 96
        if png_w*png_h>60000000: fail("Choose a smaller raster target")
        if png_w < 1 or png_h < 1: fail("target PNG dimensions are too small")
        outdir.mkdir(parents=True, exist_ok=True)
        if any(t.exists() for t in targets): fail("use a fresh output directory or stem")
        svg_bytes = etree.tostring(tree, xml_declaration=True, encoding="UTF-8", doctype=tree.docinfo.doctype or None)
        write_bytes(out_svg, svg_bytes); svg_bytes = out_svg.read_bytes()
        out_tree = parse(svg_bytes); validate_tree(out_tree.getroot()); fonts = collect_fonts(out_tree.getroot())
        references, ref_issues = validate_references(out_tree.getroot())
        notes, issues = [], list(ref_issues); png, pdf = export(svg_bytes, out_svg, png_w, png_h, pt_w, pt_h, args.dpi, issues, notes)
        png_info, pdf_info = check_exports(png, pdf, png_w, png_h, pt_w, pt_h, args.dpi, notes, issues)
        status = "ok" if png and pdf and not issues else "partial"
        audit = {"files": {"svg": str(out_svg), "png": str(png) if png else None, "pdf": str(pdf) if pdf else None, "audit": str(targets[3])},
                 "status": status, "notes": notes, "sha256": {"input": hashlib.sha256(raw).hexdigest(), "output": hashlib.sha256(svg_bytes).hexdigest()},
                 "dimensions": {"svg_px": [round(width_px, 3), round(height_px, 3)], "svg_pt": [round(pt_w, 3), round(pt_h, 3)],
                                "target_png_px": [png_w, png_h], "png": png_info, "pdf": pdf_info},
                 "applied_ids": applied, "changes": change_log, "references": references, "fonts": fonts, "issues": issues}
        write_bytes(targets[3], (json.dumps(audit, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        print(json.dumps({"status": status, "svg": str(out_svg), "png": audit["files"]["png"], "pdf": audit["files"]["pdf"], "issues": issues}, ensure_ascii=False))
        return 0 if status == "ok" else 1
    except DeliverError as exc:
        print("deliver.py: error: %s" % exc, file=sys.stderr); return 2
if __name__ == "__main__": sys.exit(main())
