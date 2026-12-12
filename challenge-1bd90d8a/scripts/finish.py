from pathlib import Path
import sys, json, argparse, hashlib, zipfile, re

def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def finish(case_path, report_path, dest):
    """Join case-specific answers to actual files, preserving unrecognized fields for review."""
    case, report=read(case_path),read(report_path)
    dest.mkdir(parents=True,exist_ok=True)
    # Keep literal field names; never classify keys using substrings.
    declared=case.get("output_contract") or {}
    specs=declared
    if isinstance(declared,dict):
        if isinstance(declared.get('properties'),dict):specs=declared["properties"]
        elif isinstance(declared.get('fields'),(list,dict)) and set(declared)<={"fields","type","required","description"}:
            specs=declared["fields"]
    if isinstance(specs,list):
        specs={r if isinstance(r,str) else (r.get("name") or r["key"]):r if isinstance(r,dict) else {} for r in specs}
    if not isinstance(specs,dict):raise ValueError("Inspect the actual contract before filling it")
    contract=dict(specs)
    if isinstance(declared,dict) and isinstance(declared.get("required"),list) and all(isinstance(v,str) for v in declared["required"]):
        contract.pop("required",None)
        for name in declared["required"]:contract.setdefault(name,{})
    result={k:None for k in contract}
    result.update(report.get("fields",{}))
    problems=list(report.get("issues",[]))
    result["case_id"]=case.get("case_id")
    if result["case_id"] is None or result["case_id"]=="":problems.append("Missing original case_id")
    if report.get("status") in ("partial","failed","error") and not problems:problems.append("Explain the reported shortfall")
    audit,actual={},{}
    def inspect_file(name):
        p=(dest/name).resolve()
        if dest.resolve() not in p.parents or not p.is_file() or not p.stat().st_size:
            raise ValueError("missing or outside output")
        ext=p.suffix.lower()
        info=dict(sha256=digest(p),size_bytes=p.stat().st_size)
        if ext==".svg":
            from xml.etree import ElementTree
            tree=ElementTree.parse(p)
            if not tree.getroot().tag.endswith('svg'):raise ValueError("No vector root")
            ids=[n.attrib['id'] for n in tree.iter() if 'id' in n.attrib]
            if len(ids)!=len(set(ids)):raise ValueError('Nonunique SVG identifiers')
            info.update(ids=len(ids),editable_text=sum(n.tag.split('}')[-1]=='text' for n in tree.iter()))
        if ext==".png":
            from PIL import Image
            with Image.open(p) as im:
                if im.format!='PNG':raise ValueError("Invalid PNG")
                info.update(pixels=im.size,dpi=im.info.get('dpi'),color=im.mode)
                im.verify()
        if ext==".pdf":
            import fitz
            with fitz.open(p) as doc:
                if not doc.is_pdf or doc.needs_pass or not len(doc):raise ValueError("Unreadable PDF")
                info.update(pages=len(doc),sizes_pt=[list(pg.rect)[2:] for pg in doc])
        if ext==".pptx":
            from pptx import Presentation
            with zipfile.ZipFile(p) as z:
                if z.testzip() is not None:raise ValueError("Office archive CRC")
            deck=Presentation(p)
            info.update(slides=len(deck.slides),notes=[i for i,s in enumerate(deck.slides,1) if s.has_notes_slide and s.notes_slide.notes_text_frame and s.notes_slide.notes_text_frame.text.strip()],layouts=[s.slide_layout.name for s in deck.slides])
            if not info['slides']:raise ValueError('No slides')
        if ext==".json":
            obj=read(p)
            if isinstance(obj,dict) and obj.get("status") in ("partial","failed","error"):
                problems.append("Review "+str(name)+" before release")
        return info
    for role,name in report.get("files",{}).items():
        try:
            names=name if isinstance(name,list) else [name]
            if not names:raise ValueError("empty file list")
            for file in names:
                if file not in audit:audit[file]=inspect_file(file)
            actual[role]=name
            if role in contract and role not in report.get("fields",{}):result[role]=name
        except Exception as exc:
            problems.append(f"{role} / {name} — {exc}")
            if role in result:result[role]=None
    def by_ext(ext):return [v for k,v in audit.items() if k.lower().endswith(ext)]
    required=('.png','.pdf','.pptx') if report.get('kind')=='slides' else ('.png','.pdf','.svg')
    for ext in required:
        if not by_ext(ext):problems.append("Need a verified "+ext+" file")
    if by_ext('.pdf'):
        expected=by_ext('.pptx')[0]['slides'] if by_ext('.pptx') else 1
        if by_ext(".pdf")[0]["pages"]!=expected:problems.append("Wrong PDF page count")
        if by_ext('.pptx') and len(by_ext('.pptx')[0]['notes'])!=expected:problems.append('Missing speaker notes')
    for k in ('summary','sources','change_record','uncertainty','visual_review'):
        result[k]=report.get(k,result.get(k))
        if k!='uncertainty' and not result[k]:problems.append('Supply '+k)
    if result.get("uncertainty") is None:problems.append("Report uncertainty explicitly")
    result["evidence"]=report.get("evidence",result.get("evidence") or result["sources"])
    result["changes"]=report.get("changes",result.get("changes") or result["change_record"])
    if "output_contract" in result:result["output_contract"]=declared
    result["artifacts"]=actual
    result["file_checks"]=audit
    result["partial_notes"]=problems
    result["status"]="partial"
    types={"array":list,"object":dict,"string":str,"integer":int,"number":(int,float),"boolean":bool}
    def inspect_field(key,val,spec):
        if val is None or (isinstance(val,str) and not val.strip()):
            problems.append("Unresolved output field "+key)
            return
        if not isinstance(spec,dict):return
        typ=spec.get("type")
        if isinstance(typ,str) and typ in types and (not isinstance(val,types[typ]) or (type(val)==bool and typ in ("integer","number"))):
            problems.append("Wrong type for "+key+", need "+typ)
            return
        if isinstance(val,dict):
            nested=spec.get("properties") or {}
            for name in spec.get("required",[]) if isinstance(spec.get("required"),list) else []:
                if name not in val:problems.append("Missing "+key+"."+name)
            if isinstance(nested,dict):
                for name in val.keys() & nested.keys():inspect_field(key+"."+name,val[name],nested[name])
        if isinstance(val,list):
            if len(val)<spec.get("minItems",0):problems.append("Too few entries in "+key)
            if isinstance(spec.get("items"),dict):
                for i,row in enumerate(val):inspect_field(f"{key}[{i}]",row,spec["items"])
    for key,spec in contract.items():inspect_field(key,result.get(key),spec)
    if not result.get("evidence"):problems.append("Link the deliverable to an actual locator")
    if report.get("verification") is not None:result["verification"]=report["verification"]
    if not problems:result["status"]="ok"
    (dest/"result.json").write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
    print(json.dumps(dict(status=result["status"],issues=problems,verified=list(actual)),ensure_ascii=False))
    return int(bool(problems))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for k in ["case","report","dest"]:parser.add_argument(k,type=Path)
    a=parser.parse_args()
    sys.exit(finish(a.case,a.report,a.dest))
