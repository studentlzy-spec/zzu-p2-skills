"""Compare a saved deck to the actual source, plan and template. Print actionable differences."""
from pptx import Presentation
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from lxml import etree
from pathlib import Path
from hashlib import sha256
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
        try:row["image"]=sha256(shape.image.blob).hexdigest()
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
        expected=before.slide_layout if mode=="edit" and before else sample.slide_layouts[row["layout"]] if sample and "layout" in row else None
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
                if row.get("chart") and str(row.get("chart_id"))==k and a and b and "chart" in a and "chart" in b and dict(a,chart=b["chart"])==b:continue
                if not (a and b and a['name'] in row.get('patch',{}) and dict(a,text=row['patch'][a['name']])==b):
                    issues.append(f'Page {i}, shape {k} outside patch')
            for name,value in row.get('patch',{}).items():
                if [s.get('text') for s in new.values() if s['name']==name]!=[value]:issues.append(f"Page {i} missing patch {name}")
            if before is not None and not row.get("notes"):
                def note(s):return s.notes_slide.notes_text_frame.text if s.has_notes_slide else ""
                if note(before)!=note(slide):issues.append(f"Page {i} notes changed")
        if mode=='adapt':
            if row.get('source_chart_id') is not None:
                ref=orig.get(str(row['source_chart_id']),{})
                if not ref.get('workbook') or not ref.get('chart') or not any(
                    (v.get('workbook'),v.get('chart'))==(ref['workbook'],ref['chart']) for v in new.values()):
                    issues.append(f'Page {i}: source chart XML and embedded workbook were not preserved together')
            for kind in ("chart","image"):
                n=sum(kind in rec for rec in orig.values())-sum(kind in rec for rec in new.values())
                if n>0 and not row.get("deviation"):issues.append(f"Page {i} lost {n} {kind}(s). Replace or document.")
        pages.append(dict(page=i,source_slide=idx,layout=str(layout.part.partname),master=str(layout.slide_master.part.partname),shape_delta=delta,deviation=row.get("deviation")))
    report=dict(status="partial" if issues else "ok",issues=issues,pages=pages,scope="Top-level shape attributes, theme, IDs, image/chart digests and layout links. Inspect groups, animations and formatting visually.")
    (folder/"comparison.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    print(report['status'],issues)
    return int(bool(issues))
if __name__=="__main__":sys.exit(compare(*map(Path,sys.argv[1:3])))
