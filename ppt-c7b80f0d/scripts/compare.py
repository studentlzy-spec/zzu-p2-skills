"""Compare a saved deck to the actual source, plan and template. Print actionable differences."""
from pptx import Presentation
from pathlib import Path
from hashlib import sha256
import json,sys,zipfile

def assets(path):
    from lxml import etree
    import posixpath
    # Notes may legitimately bring a separate theme. Follow every slide master.
    themes={}
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if not n.startswith('ppt/slideMasters/_rels/') or not n.endswith('.xml.rels'): continue
            for rel in etree.fromstring(z.read(n)):
                if rel.get('Type','').endswith('/theme'):
                    target=posixpath.normpath(posixpath.join('ppt/slideMasters',rel.get('Target'))).lstrip('/')
                    themes[n]=(target,sha256(z.read(target)).hexdigest())
    return themes

def inventory(slide):
    rows={}
    for shape in slide.shapes:
        row=dict(name=shape.name,box=[shape.left,shape.top,shape.width,shape.height],kind=str(shape.shape_type))
        if shape.has_text_frame:row["text"]=shape.text
        if shape.has_chart:row["chart"]=sha256(shape.chart.part.blob).hexdigest()
        try:row["image"]=sha256(shape.image.blob).hexdigest()
        except (ValueError,AttributeError):pass
        rows[str(shape.shape_id)]=row
    return rows

def compare(plan,folder):
    p=json.loads(plan.read_text(encoding='utf8'))
    out=folder/'talk.pptx'
    mode=p['mode']
    result=Presentation(out)
    base=plan.parent/p["source"] if p.get("source") else None
    old=Presentation(base) if base else None
    template=plan.parent/p['template'] if p.get('template') and mode!='edit' else base
    sample=Presentation(template) if template else None
    issues=[]
    pages=[]
    if sample:
        if assets(template)!=assets(out):issues.append('Theme bytes differ. Check the affected master.')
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
        if row.get("figure"):
            path=(plan.parent/row["figure"]).resolve()
            digest=sha256(path.read_bytes()).hexdigest() if path.is_file() else None
            if digest is None or digest not in [x.get("image") for x in new.values()]:
                issues.append(f'Page {i}: panel missing or different from the supplied image')
            if row.get("image_sha256") and row["image_sha256"]!=digest:
                issues.append(f'Page {i}: original panel digest mismatch')
        orig=inventory(before) if before is not None else {}
        delta={k:dict(before=orig.get(k),after=new.get(k)) for k in sorted(set(orig)|set(new)) if orig.get(k)!=new.get(k)}
        if mode=="edit":
            for k,entry in delta.items():
                a,b=entry["before"],entry["after"]
                if not (a and b and a['name'] in row.get('patch',{}) and dict(a,text=row['patch'][a['name']])==b):
                    issues.append(f'Page {i}, shape {k} outside patch')
            for name,value in row.get('patch',{}).items():
                if [s.get('text') for s in new.values() if s['name']==name]!=[value]:issues.append(f"Page {i} missing patch {name}")
            if before is not None and not row.get("notes"):
                def note(s):return s.notes_slide.notes_text_frame.text if s.has_notes_slide else ""
                if note(before)!=note(slide):issues.append(f"Page {i} notes changed")
        if mode=='adapt':
            for kind in ("chart","image"):
                n=sum(kind in rec for rec in orig.values())-sum(kind in rec for rec in new.values())
                if n>0 and not row.get("deviation"):issues.append(f"Page {i} lost {n} {kind}(s). Replace or document.")
        pages.append(dict(page=i,source_slide=idx,layout=str(layout.part.partname),master=str(layout.slide_master.part.partname),shape_delta=delta,deviation=row.get("deviation")))
    report=dict(status="partial" if issues else "ok",issues=issues,pages=pages,scope="Top-level shape attributes, theme, IDs, image/chart digests and layout links. Inspect groups, animations and formatting visually.")
    (folder/"comparison.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    print(report['status'],issues)
    return int(bool(issues))
if __name__=="__main__":sys.exit(compare(*map(Path,sys.argv[1:3])))
