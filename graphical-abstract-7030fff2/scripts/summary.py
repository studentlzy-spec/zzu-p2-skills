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
        return E.SubElement(root,"g",id="group-"+key,**{"data-ref":str(s["refs"].get(key,""))})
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
    text(g,"measure",78,205,s['measure']+" ("+s["unit"]+")",26,1050,ink)
    rows=s["pair"]
    if len(rows)!=2 or not s['unit'].strip() or not s["measure"].strip():raise ValueError('Need two rows, measure and units')
    values=[float(row["value"]) for row in rows]
    if not all(math.isfinite(v) and v>=0 for v in values) or max(values)<=0:raise ValueError('Use a different scale for this input')
    for i,row in enumerate(rows):
        y=242+92*i
        text(g,"groupname"+str(i),80,y+34,row["name"],23,184,ink)
        w=635*values[i]/max(values)
        rowg=E.SubElement(g,"g",id="bar-"+str(i),**{"data-ref":str(row["ref"])})
        if not row['ref']:problems.append("Need row locator")
        box(rowg,285,y,w,46,[ink,green][i])
        text(rowg,"amount"+str(i),308+w,y+36,row["value"],34,160,ink)
    text(group("claim"),"claim",48,514,s["claim"],37,1100,green)
    text(group("boundary"),"boundary",48,570,s["boundary"],23,1100,"#465769")
    E.ElementTree(root).write(out/'summary.svg',encoding='utf8',xml_declaration=True)
    (out/'summary-audit.json').write_text(json.dumps(dict(status='partial' if problems else 'ok',issues=problems,refs=s['refs'],pair=rows,sha256=hashlib.sha256(plan.read_bytes()).hexdigest()),default=str,ensure_ascii=False,indent=2),encoding='utf8')
    print(problems)
    return int(bool(problems))

if __name__=="__main__":sys.exit(build(*map(Path,sys.argv[1:3])))
