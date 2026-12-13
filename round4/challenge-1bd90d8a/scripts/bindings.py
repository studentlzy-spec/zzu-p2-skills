"""Check the final SVG against expected evidence and an optional edit scope."""
from pathlib import Path
import argparse, hashlib, json
from collections import defaultdict
from lxml import etree as ET

def parse(p):
    return ET.fromstring(p.read_bytes(),ET.XMLParser(no_network=True,resolve_entities=False,load_dtd=False))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(s):return " ".join(str(s).split())

def indexes(root,issues,which):
    ids={}
    for e in root.iter():
        if not isinstance(e.tag,str) or "id" not in e.attrib:continue
        key=e.get("id")
        if key in ids or not key.strip():issues.append(f"{which} has duplicate/empty id {key}")
        ids[key]=e
    return ids

def flattened(node):
    return "".join(node.itertext()).strip()

def compare(a,b,path,changes):
    """Track structure as well as edits even on unnamed children."""
    if a.tag!=b.tag or a.get("id")!=b.get("id"):
        changes.append(dict(path=path,field="structure",before=[str(a.tag),a.get("id")],after=[str(b.tag),b.get("id")]))
        return
    for name in sorted(set(a.keys())|set(b.keys())):
        if a.get(name)!=b.get(name):
            changes.append(dict(id=b.get("id"),path=path,field="@"+name,before=a.get(name),after=b.get(name)))
    for field in ("text","tail"):
        x,y=getattr(a,field),getattr(b,field)
        if x!=y and ((x or '').strip() or (y or '').strip() or str(a.tag).split('}')[-1] in ("text","tspan")):
            changes.append(dict(id=b.get("id"),path=path,field=field,before=x,after=y))
    aa=[c for c in a if isinstance(c.tag,str)]
    bb=[c for c in b if isinstance(c.tag,str)]
    if len(aa)!=len(bb):
        changes.append(dict(path=path,field="children",before=len(aa),after=len(bb)))
        return
    for n,(x,y) in enumerate(zip(aa,bb)):compare(x,y,path+"/"+str(n),changes)

def check(svg,ledger,out,before=None,edits=None):
    problems,records,changes=[],[],[]
    root=parse(svg)
    ids=indexes(root,problems,"final")
    rows=json.loads(ledger.read_text(encoding="utf-8-sig"))
    if not isinstance(rows,list) or not rows:raise ValueError("supply a list of expected SVG elements with sources")
    by_ref=defaultdict(list)
    for i,row in enumerate(rows,1):
        k=row.get("id")
        ref=row.get("ref")
        if not isinstance(ref,str) or not ref.strip():problems.append(f"row {i} lacks a locator")
        else:by_ref[ref].append(k)
        el=ids.get(k)
        rec=dict(expected=row,found=el is not None)
        records.append(rec)
        if el is None:
            problems.append(f"Cannot locate {k}");continue
        rec["tag"]=ET.QName(el).localname
        rec["observed_text"]=flattened(el)
        if "text" in row and norm(rec["observed_text"])!=norm(row["text"]):problems.append(f"{k} text mismatch")
        rec["observed_attrs"]={name:el.get(name) for name in row.get("attrs",{})}
        for name,v in row.get("attrs",{}).items():
            if el.get(name)!=str(v):problems.append(f"{k} attribute mismatch: {name}")
        if 'bar' in row:
            from foreign import bar
            try:rec['csv_bar']=bar(el,row,ledger.parent)
            except Exception as ex:problems.append(f"{k} cannot verify bar: {ex}")
        if row.get("parent"):
            if not any(e.get('id')==row['parent'] for e in el.iterancestors()):
                problems.append(f"{k} is outside {row['parent']}")
        if row.get("legend_id"):
            leg=ids.get(row["legend_id"])
            key=row.get("channel","fill")
            if leg is None or not el.get(key) or el.get(key)!=leg.get(key):problems.append(f"{k} direct {key} differs from legend or is missing")
    if before:
        original=parse(before)
        indexes(original,problems,"original")
        compare(original,root,"svg",changes)
        if edits:
            expected={}
            for item in json.loads(edits.read_text(encoding="utf-8-sig")):
                k=item['id']
                if "text" in item:expected[k,"text"]=str(item["text"])
                for name,value in item.get("attrs",{}).items():expected[k,"@"+name]=str(value)
            for d in changes:
                key=(d.get("id"),d["field"])
                if key not in expected or expected[key]!=(d["after"] or ""):
                    problems.append(f"Change outside requested scope: {key} at {d['path']}")
            for (k,field),val in expected.items():
                el=ids.get(k)
                if el is None or ((el.text or "") if field=="text" else el.get(field[1:]))!=val:
                    problems.append(f"Requested change missing: {k} {field}")
    elif edits:problems.append("Need original SVG to compare edits")
    doc=dict(status="partial" if problems else "ok",issues=problems,svg_sha256=digest(svg),
        before_sha256=digest(before) if before else None,ledger_sha256=digest(ledger),
        elements=records,by_reference=by_ref,changes=changes,scope="Declared elements and direct XML attributes. Check inherited styles, transforms, visibility, scientific meaning and completeness visually.")
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding="utf8")
    print(doc["status"],len(records),"bindings,",len(changes),"changes",problems[:10])
    return int(bool(problems))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('svg','ledger','out','--before','--edits'):p.add_argument(key,type=Path)
    a=p.parse_args()
    if any(x and a.out.resolve()==x.resolve() for x in (a.svg,a.ledger,a.before,a.edits)):p.error("output conflicts with input")
    raise SystemExit(check(**vars(a)))
