"""Second read of the native rectangular drawing. Uses final visible boxes, not planned boxes."""
import sys,json,math
from pathlib import Path
from lxml import etree as E

def at(pt,b):
    x,y,w,h=b;a,c=pt
    return x<=a<=x+w and y<=c<=y+h and (a in (x,x+w) or c in (y,y+h))

def hits(a,b,rect):
    x,y,w,h=rect
    l,r=sorted((a[0],b[0]));t,u=sorted((a[1],b[1]))
    if l!=r and t!=u:raise ValueError('non-orthogonal segment')
    return l<x+w and r>x and t<y+h and u>y

def points(el):
    return [tuple(map(float,p.split(','))) for p in el.get('points','').split()]

def verify(spec,svg):
    root=E.parse(str(svg),E.XMLParser(resolve_entities=False,no_network=True))
    ids={};issues=[];checks=[]
    for el in root.iter():
        if not isinstance(el.tag,str):continue
        k=el.get('id')
        if k:
            if k in ids:issues.append('Duplicate ID '+k)
            ids[k]=el
        if any(el.get(a) for a in ('transform','style','mask','clip-path')):issues.append('Inspect transformed or styled figure independently')
    boxes={}
    for n in spec['nodes']:
        key=n['id']
        try:
            box=ids['box-'+key]
            rect=tuple(float(box.get(v)) for v in ('x','y','width','height'))
            if min(rect[2:])<=0 or not all(map(math.isfinite,rect)):raise ValueError('invalid box')
            boxes[key]=rect
            if not n.get('ref') or ids['node-'+key].get('data-ref')!=n['ref']:issues.append('Node source '+key)
        except Exception as ex:issues.append(key+' '+str(ex))
    for e in spec['edges']:
        key=e['id'];kind=e['kind']
        try:
            group=ids['edge-'+key]
            if not e.get('ref') or any(group.get('data-'+v)!=e[v] for v in ('src','dst','kind','ref')):issues.append(key+' provenance')
            legend=ids['legend-'+kind]
            if not spec['legend'][kind] or ids['legend-text-'+kind].text!=spec['legend'][kind] or group[0].get('stroke')!=legend[0].get('stroke'):issues.append(key+' legend')
            if e.get('label') and ids['edge-label-'+key].text!=e['label']:issues.append(key+' label')
            if kind=='dashed':
                lines=[c for c in group if E.QName(c).localname=='line']
                segs=[((float(c.get('x1')),float(c.get('y1'))),(float(c.get('x2')),float(c.get('y2')))) for c in lines]
                if any(math.dist(a[1],b[0])>10 for a,b in zip(segs,segs[1:])):issues.append(key+' dashed gap')
            else:
                pts=points(group[0])
                segs=list(zip(pts,pts[1:]))
            start,end=segs[0][0],segs[-1][1]
            if kind in ('arrow','dashed'):
                if E.QName(group[-1]).localname!='polygon':raise ValueError('missing tip')
                tip,a,b=points(group[-1])
                if math.dist(tip,end)>(10 if kind=='dashed' else .05):issues.append(key+' detached tip')
                v=[end[j]-segs[-1][0][j] for j in (0,1)]
                if sum(v[j]*(2*tip[j]-a[j]-b[j]) for j in (0,1))<=0:issues.append(key+' reversed tip')
                end=tip
            elif kind=='plain' and len(group)!=1:issues.append(key+' unexpected terminal')
            elif kind=='stop':
                c=group[-1]
                if E.QName(c).localname!='line' or not all(abs((float(c.get(j+'1'))+float(c.get(j+'2')))/2-end[i])<.1 for i,j in enumerate('xy')):issues.append(key+' stop position')
            if not at(start,boxes[e['src']]) or not at(end,boxes[e['dst']]):issues.append(key+' endpoint')
            for name,box in boxes.items():
                if any(hits(a,b,box) for a,b in segs):issues.append(key+' crosses '+name)
            checks.append(dict(edge=key,start=start,end=end,segments=len(segs)))
        except Exception as ex:issues.append(key+' '+str(ex))
    return dict(status='partial' if issues else 'ok',issues=list(dict.fromkeys(issues)),links=checks)
if __name__=='__main__':
    plan,svg,dest=map(Path,sys.argv[1:])
    report=verify(json.loads(plan.read_text('utf-8-sig')),svg)
    dest.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print(report['status'],report['issues'])
    sys.exit(int(bool(report['issues'])))
