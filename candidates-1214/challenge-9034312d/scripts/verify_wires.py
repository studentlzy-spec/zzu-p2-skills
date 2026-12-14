"""Measure actual paths in a native export. Coordinates are SVG user units."""
from xml.etree import ElementTree as ET
from pathlib import Path
import re, math

def points(d):
    nums=list(map(float,re.findall(r'[-+]?(?:\d+\.?\d*|\.\d+)',d)))
    return list(zip(nums[::2],nums[1::2]))

def near(a,b,tol=.28):
    return abs(a-b)<=tol

def boundary(box,p):
    left,top,right,bottom=box
    x,y=p
    return ((near(x,left) or near(x,right)) and top-.25<=y<=bottom+.25 or
            (near(y,top) or near(y,bottom)) and left-.25<=x<=right+.25)

def crosses(a,b,box):
    x,y=a
    u,v=b
    l,t,r,f=box
    return ((near(x,u) and l+.35<x<r-.35 and min(y,v)<f-.35 and max(y,v)>t+.35)
         or (near(y,v) and t+.35<y<f-.35 and min(x,u)<r-.35 and max(x,u)>l+.35))

def bounds(group):
    shape=list(group)[1]
    kind=shape.tag.rsplit('}',1)[-1]
    if kind=='rect':
        x,y,w,h=[float(shape.get(n)) for n in ('x','y','width','height')]
        return x,y,x+w,y+h
    if kind=='ellipse':
        x,y,w,h=[float(shape.get(n)) for n in ('cx','cy','rx','ry')]
        return x-w,y-h,x+w,y+h
    corners=points(shape.get('points',''))
    x,y=zip(*corners)
    return min(x),min(y),max(x),max(y)

def audit(spec,svg):
    from drawkit import STYLE
    root=ET.fromstring(svg)
    ids={e.get('id'):e for e in root.iter() if e.get('id')}
    findings=[]; rows=[]
    if sum(bool(e.get('id')) for e in root.iter())!=len(ids):findings.append('Duplicate element IDs')
    boxes={n['id']:bounds(ids['node-'+n['id']]) for n in spec['nodes']}
    layer=list(ids['layer-edges'])
    for e in spec['edges']:
        rel=e.get('rel','association')
        if rel=='containment' and not spec.get('draw_containment'):continue
        k=e.get('id') or e['from']+'->'+e['to']
        line=ids.get('edge-'+k)
        if line is None or line not in layer:
            findings.append(k+' missing editable path')
            continue
        pts=points(line.get('d',''))
        if len(pts)<2:
            findings.append(k+' empty path')
            continue
        for role,pt in [('from',pts[0]),('to',pts[-1])]:
            key=e[role]
            if not boundary(boxes[key],pt) and e['from']!=e['to']:
                findings.append(k+' wrong '+role+' endpoint at '+key)
            if line.get('data-'+role)!=key or line.get('data-'+role+'-port','')!=(e.get(role+'_port') or ''):
                findings.append(k+' changed '+role+' or port')
        if 'C' not in line.get('d',''):
            for name,rect in boxes.items():
                if any(crosses(a,b,rect) for a,b in zip(pts,pts[1:])):
                    findings.append(k+' intersects '+name)
        shape,color,_=STYLE.get(rel,STYLE['association'])
        if line.get('class')!='edge rel-'+rel or line.get('stroke')!=color:
            findings.append(k+' relation style changed')
        if shape!='none':
            j=layer.index(line)+1
            tip=layer[j] if j<len(layer) else None
            if tip is None or tip.get('class')!='edge-terminal':
                findings.append(k+' missing terminal')
            else:
                x,y=pts[-1]
                px,py=next((p for p in reversed(pts[:-1]) if p!=pts[-1]),pts[-1])
                angle=math.degrees(math.atan2(y-py,x-px))
                v=list(map(float,re.findall(r'-?[\d.]+',tip.get('transform',''))))
                if len(v)!=3 or not near(v[0],x) or not near(v[1],y) or abs((v[2]-angle+180)%360-180)>.3:
                    findings.append(k+' terminal moved or reversed')
        rows.append(dict(id=k,start=pts[0],end=pts[-1],source=e['from'],target=e['to'],
                         ports=[e.get('from_port'),e.get('to_port')],evidence=e.get('evidence')))
    return dict(checked=len(rows),wires=rows,issues=findings,
                scope='Native diagram bounds, path endpoints, port identities and terminal angles. Inspect loops and curved outlines visually.')

if __name__=='__main__':
    import sys,json
    spec,svg=map(Path,sys.argv[1:3])
    result=audit(json.loads(spec.read_text(encoding='utf-8-sig')),svg.read_text(encoding='utf-8-sig'))
    print(json.dumps(result,indent=2,ensure_ascii=False))
    raise SystemExit(int(bool(result['issues'])))
