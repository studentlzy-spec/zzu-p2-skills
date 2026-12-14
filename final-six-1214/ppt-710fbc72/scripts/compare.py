"""Compare a saved deck to the actual source, plan and template. Print actionable differences."""
from pptx import Presentation
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pathlib import Path
from hashlib import sha256
from lxml import etree
from pptx.oxml.ns import qn
import json,sys

def assets(prs):
    # Follow each slide master to its own theme. Adding the first presenter
    # note may create a separate notes master and an unrelated theme part.
    return {str(master.part.partname): sorted(
                (str(link.target_part.partname),sha256(link.target_part.blob).hexdigest())
                for link in master.part.rels.values()
                if link.reltype.endswith("/theme") and not link.is_external)
            for master in prs.slide_masters}

def inventory(slide):
    rows={}
    for shape in slide.shapes:
        row=dict(name=shape.name,box=[shape.left,shape.top,shape.width,shape.height],kind=str(shape.shape_type))
        if shape.has_text_frame:row["text"]=shape.text
        if shape.has_chart:
            part=shape.chart.part
            xml=etree.fromstring(part.blob)
            for el in xml.iter(qn("c:externalData")):el.set(qn("r:id"),"embedded")
            row["chart"]=sha256(etree.tostring(xml,method="c14n")).hexdigest()
            wb=next((r for r in part.rels.values() if r.reltype==RT.PACKAGE and not r.is_external),None)
            if wb is not None:row["workbook"]=sha256(wb.target_part.blob).hexdigest()
        try:
            from panel import frame
            row['image']=sha256(shape.image.blob).hexdigest()
            row['view']=frame(shape)
        except (ValueError,AttributeError):pass
        rows[str(shape.shape_id)]=row
    return rows

def compare(plan,folder):
    p=json.loads(plan.read_text(encoding='utf8'))
    out=folder/'presentation.pptx'
    mode=p['mode']
    result=Presentation(out)
    base=plan.parent/p["source"] if p.get("source") else None
    old=Presentation(base) if base else None
    template=plan.parent/p['template'] if p.get('template') and mode!='edit' else base
    sample=Presentation(template) if template else None
    issues=[]
    pages=[]
    if sample:
        if assets(sample)!=assets(result):issues.append('Theme bytes differ. Check the affected master.')
        if (sample.slide_width,sample.slide_height)!=(result.slide_width,result.slide_height):issues.append("Slide dimensions changed")
    if len(result.slides)!=p["count"]:issues.append('Count mismatch')
    for i,slide in enumerate(result.slides,1):
        row=next((r for r in p["slides"] if r.get("source_slide")==i),{}) if mode=="edit" else p["slides"][i-1]
        idx=row.get('source_slide',i if mode=="edit" else None)
        before=old.slides[idx-1] if old and idx and 0<idx<=len(old.slides) else None
        expected=before.slide_layout if mode=="edit" and before else None
        if sample and mode!="edit" and "layout" in row:
            try:expected=sample.slide_masters[row.get("master_index",0)].slide_layouts[row["layout"]]
            except (IndexError,TypeError):issues.append(f"Page {i} invalid master/layout")
        layout=slide.slide_layout
        if expected is not None and (expected.name,str(expected.part.partname),str(expected.slide_master.part.partname))!=(layout.name,str(layout.part.partname),str(layout.slide_master.part.partname)):
            issues.append(f"Page {i} master/layout differs")
        new=inventory(slide)
        orig=inventory(before) if before is not None else {}
        delta={k:dict(before=orig.get(k),after=new.get(k)) for k in sorted(set(orig)|set(new)) if orig.get(k)!=new.get(k)}
        if mode=="edit":
            expected_text={}
            selectors=set()
            rules=row.get("replacements",[])
            if not isinstance(rules,list):
                issues.append(f"Page {i} replacements must be a list")
                rules=[]
            for num,rule in enumerate(rules,1):
                if not isinstance(rule,dict):rule={}
                sid=rule.get("shape_id")
                k=str(sid)
                a=orig.get(k,{})
                current=expected_text.get(k,a.get('text'))
                old_text,change=rule.get("before"),rule.get("after")
                if (type(sid)!=int or current is None or not isinstance(old_text,str) or not old_text
                    or not isinstance(change,str) or current.count(old_text)!=1 or a['name'] in row.get("patch",{})
                    or (k,old_text) in selectors):
                    issues.append(f"Page {i} invalid or conflicting replacement {num}")
                    continue
                selectors.add((k,old_text))
                expected_text[k]=current.replace(old_text,change,1)
            for k,value in expected_text.items():
                if new.get(k)!=dict(orig[k],text=value):
                    issues.append(f"Page {i} shape {k} misses the planned replacement or changed other properties")
            for k,entry in delta.items():
                a,b=entry["before"],entry["after"]
                if k in expected_text:continue
                if row.get("chart") and str(row.get("chart_id"))==k and a and b and "chart" in a and "chart" in b and dict(a,chart=b['chart'],workbook=b.get('workbook'))==b:continue
                if not (a and b and a['name'] in row.get('patch',{}) and dict(a,text=row['patch'][a['name']])==b):
                    issues.append(f'Page {i}, shape {k} outside patch')
            for name,value in row.get('patch',{}).items():
                if [s.get('text') for s in new.values() if s['name']==name]!=[value]:issues.append(f"Page {i} missing patch {name}")
            if before is not None and not row.get("notes"):
                def note(s):return s.notes_slide.notes_text_frame.text if s.has_notes_slide else ""
                if note(before)!=note(slide):issues.append(f"Page {i} notes changed")
        if mode=='adapt':
            def flatten(container):
                for sh in container:
                    if sh.has_text_frame and sh.text.strip():yield str(sh.shape_id),sh.name,sh.text
                    if hasattr(sh,"shapes"):yield from flatten(sh.shapes)
            norm=lambda v:" ".join(str(v).split())
            output_text=[norm(t) for _,_,t in flatten(slide.shapes)]
            decisions=row.get("text_decisions") or {}
            if before is not None:
                for tid,name,text in flatten(before.shapes):
                    keep=all(any(norm(ln) in new_text for new_text in output_text) for ln in text.splitlines() if ln.strip())
                    if keep:continue
                    choice=decisions.get(tid,{})
                    if isinstance(choice,dict) and str(choice.get("reason") or "").strip():
                        if choice.get("omit") is True:continue
                        mapped=norm(choice.get("replacement") or "")
                        if mapped and any(mapped in z for z in output_text):continue
                    issues.append(f"Page {i} source text not accounted for: shape {tid} ({name}): {text[:95]}")
            sid=row.get("source_picture_id")
            if sid is not None:
                expected_image=orig.get(str(sid),{}).get("image")
                if not expected_image or not any(v.get("image")==expected_image and v.get("view")==orig[str(sid)].get("view") for v in new.values()):
                    issues.append(f"Page {i} differs from original picture {sid} on source page {idx}")
            cid=row.get("source_chart_id")
            if cid is not None:
                src_chart=orig.get(str(cid))
                out_charts=[rec for rec in new.values() if "chart" in rec]
                if not src_chart or "chart" not in src_chart:
                    issues.append(f"Page {i}: source chart {cid} not found on source page {idx}")
                elif not out_charts:
                    issues.append(f"Page {i}: source chart {cid} missing from output")
                else:
                    if not any(rec["chart"]==src_chart["chart"] for rec in out_charts):
                        issues.append(f"Page {i}: source chart {cid} content differs")
                    expected_wb=src_chart.get("workbook")
                    if not expected_wb or not any(rec.get("workbook")==expected_wb for rec in out_charts):
                        issues.append(f"Page {i}: workbook bytes for source chart {cid} differ from source")
            # Charts are never hidden by a generic deviation; a lost chart is always reported.
            lost_charts=sum("chart" in rec for rec in orig.values())-sum("chart" in rec for rec in new.values())
            if lost_charts>0:issues.append(f"Page {i} lost {lost_charts} chart(s). Replace or document.")
            lost_images=sum("image" in rec for rec in orig.values())-sum("image" in rec for rec in new.values())
            if lost_images>0:issues.append(f"Page {i} lost {lost_images} image(s). Replace or document.")
        pages.append(dict(page=i,source_slide=idx,layout=str(layout.part.partname),master=str(layout.slide_master.part.partname),shape_delta=delta,
                          charts=[dict(chart=rec.get("chart"),workbook=rec.get("workbook")) for rec in new.values() if "chart" in rec],
                          text_decisions=row.get("text_decisions",{}),deviation=row.get("deviation")))
    if mode=='adapt':
        expected_charts=sum(1 for r in p["slides"] if r.get("source_chart_id") is not None or r.get("chart"))
        actual_charts=sum(1 for s in result.slides for rec in inventory(s).values() if "chart" in rec)
        if expected_charts!=actual_charts:
            issues.append(f"Chart count mismatch: plan has {expected_charts} source_chart_id entries, output has {actual_charts} charts")
    report=dict(status="partial" if issues else "ok",issues=issues,pages=pages,scope="Top-level shape attributes, theme, IDs, image/chart digests, embedded chart workbook digests and layout links. Inspect groups, animations and formatting visually.")
    (folder/"comparison.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    print(report['status'],issues)
    return int(bool(issues))
if __name__=="__main__":sys.exit(compare(*map(Path,sys.argv[1:3])))
