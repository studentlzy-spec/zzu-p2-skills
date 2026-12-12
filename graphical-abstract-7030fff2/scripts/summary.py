"""Create a compact quantitative summary only for a sourced pair on a common zero-based scale."""
from pathlib import Path
from xml.etree import ElementTree as E
import json, math, sys, unicodedata, hashlib
from decimal import Decimal

def build(plan,out):
    s=json.loads(plan.read_text(encoding='utf8'),parse_float=Decimal)
    out.mkdir(exist_ok=True,parents=True)
    root=E.Element("svg",xmlns="http://www.w3.org/2000/svg",width="1200",height="620",viewBox="0 0 1200 620")
    def box(parent,x,y,w,h,c):
        E.SubElement(parent,'rect',dict(x=str(x),y=str(y),width=str(w),height=str(h),fill=c))
    def text(p,key,x,y,value,sz,space,c):
        val=str(value)
        size=min(sz,int(space/max(1,sum(1.04 if unicodedata.east_asian_width(ch) in "WF" else 0.61 for ch in val))))
        if size<17 or not val.strip():problems.append("Review text length and content "+key)
        E.SubElement(p,'text',dict(id=key,x=str(x),y=str(y),fill=c,**{'font-size':str(max(14,size)),'font-family':'Arial, sans-serif'})).text=val
    def group(key):
        if not s["refs"].get(key):problems.append('Missing reference '+key)
        return E.SubElement(root,"g",id="group-"+key,**{"data-ref":str(s["refs"].get(key) or "")})
    problems=[]
    ink,green="#102f48","#006f69"
    box(root,0,0,1200,620,"#ffffff")
    box(root,0,0,1200,10,green)
    g=group('question')
    text(g,"question",48,75,s["question"],42,1100,ink)
    g=group('method')
    text(g,"method",48,122,s["method"],25,1090,"#425c6a")
    g=group("result")
    box(g,48,160,1104,283,"#f1f6f7")
    rows=s["pair"]
    if len(rows)!=2 or not s['unit'].strip() or not s["measure"].strip():raise ValueError('Need two rows, measure and units')
    if any(type(row.get("value")) is bool for row in rows):raise ValueError("Boolean values are not counts")
    values=[float(row["value"]) for row in rows]
    if not all(math.isfinite(v) and v>=0 for v in values) or max(values)<=0:raise ValueError('Use a different scale for this input')
    comparison=None
    cmp=s.get("comparison")
    if "comparison" in s and cmp is None:problems.append("Comparison must be an object when provided")
    if cmp is not None:
        c_op=cmp.get("operation") if isinstance(cmp,dict) else None
        c_val=cmp.get("value") if isinstance(cmp,dict) else None
        c_unit=cmp.get("unit") if isinstance(cmp,dict) else None
        c_ref=cmp.get("ref") if isinstance(cmp,dict) else None
        valid=True
        if not isinstance(cmp,dict):
            problems.append("Comparison must be an object");valid=False
        if c_op!="difference":
            problems.append("Comparison operation must be difference");valid=False
        if not (isinstance(c_unit,str) and c_unit.strip()):
            problems.append("Comparison needs a unit");valid=False
        elif c_unit.strip()!=s["unit"].strip():
            problems.append("Comparison unit does not match pair unit");valid=False
        if not (isinstance(c_ref,str) and c_ref.strip()):
            problems.append("Comparison needs a reference");valid=False
        if not all(isinstance(r,dict) and isinstance(r.get("ref"),str) and r["ref"].strip() for r in rows):
            problems.append("Comparison needs row locators");valid=False
        stated=None
        if c_val is None or (isinstance(c_val,str) and not c_val.strip()):
            problems.append("Comparison needs a numeric value");valid=False
        else:
            try:stated=Decimal(str(c_val))
            except Exception:stated=None
            if stated is None or not stated.is_finite():
                problems.append("Comparison value must be finite");valid=False
        computed=None
        if valid:
            computed=Decimal(str(rows[1]["value"]))-Decimal(str(rows[0]["value"]))
            if computed!=stated:
                problems.append("Comparison difference mismatch");valid=False
        comparison={"computed":computed,"stated":stated,"ref":c_ref,"unit":c_unit,"valid":valid}
    text(g,"measure",78,205,s['measure']+" ("+s["unit"]+")",26,640 if comparison and comparison["valid"] else 1050,ink)
    if comparison and comparison["valid"]:
        delta="+"+str(comparison["computed"]) if comparison["computed"]>0 else str(comparison["computed"])
        text(g,"comparison",740,205,"Row 2 - Row 1 = "+delta+" "+s["unit"],26,400,green)
    for i,row in enumerate(rows):
        y=242+92*i
        text(g,"groupname"+str(i),80,y+34,row["name"],23,184,ink)
        w=635*values[i]/max(values)
        rowg=E.SubElement(g,"g",id="bar-"+str(i),**{"data-ref":str(row.get("ref") or "")})
        if not str(row.get('ref') or '').strip():problems.append("Need row locator")
        box(rowg,285,y,w,46,[ink,green][i])
        text(rowg,"amount"+str(i),308+w,y+36,row["value"],34,160,ink)
    text(group("claim"),"claim",48,514,s["claim"],37,1100,green)
    text(group("boundary"),"boundary",48,570,s["boundary"],23,1100,"#465769")
    E.ElementTree(root).write(out/'summary.svg',encoding='utf8',xml_declaration=True)
    audit=dict(status='partial' if problems else 'ok',issues=problems,refs=s['refs'],pair=rows,sha256=hashlib.sha256(plan.read_bytes()).hexdigest())
    if s.get("comparison") is not None:audit["comparison"]=comparison
    (out/'summary-audit.json').write_text(json.dumps(audit,default=str,ensure_ascii=False,indent=2),encoding='utf8')
    print(problems)
    return int(bool(problems))

if __name__=="__main__":sys.exit(build(*map(Path,sys.argv[1:3])))
