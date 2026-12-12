"""Specified geometry -> native SVG and routed polylines. Coordinates are CSS px."""
from itertools import combinations, product
from collections import defaultdict
import argparse, json, heapq, unicodedata, hashlib
from pathlib import Path
from xml.etree import ElementTree as E

def corners(b,pad=0):
    x,y,w,h=b
    return x-pad,y-pad,x+w+pad,y+h+pad

def hits(p,q,boxes):
    x,y=p
    u,v=q
    for l,t,r,b in boxes:
        if x==u and l<x<r and min(y,v)<b and max(y,v)>t:return True
        if y==v and t<y<b and min(x,u)<r and max(x,u)>l:return True
    return False

def ports(b):
    l,t,r,d=corners(b)
    for x,y,dx,dy in [(r,(t+d)/2,1,0),(l,(t+d)/2,-1,0),((l+r)/2,t,0,-1),((l+r)/2,d,0,1)]:
        yield (x,y),(x+dx*15,y+dy*15)

def route(a,b,boxes,W,H,used):
    obstacles=[corners(box,12) for box in boxes]
    A,B=list(ports(a)),list(ports(b))
    xs,ys={20,W-20},{70,H-65}
    for l,t,r,d in obstacles:xs.update([l,r]);ys.update([t,d])
    for p,(x,y) in A+B:xs.add(x);ys.add(y)
    graph=defaultdict(list)
    for flip,cols,rows in ((0,xs,ys),(1,ys,xs)):
        for c in sorted(cols):
            last=None
            for r in sorted(rows):
                p=(r,c) if flip else (c,r)
                if not (16<=p[0]<=W-16 and 62<=p[1]<=H-58):continue
                if any(l<p[0]<right and t<p[1]<bottom for l,t,right,bottom in obstacles):continue
                if last and not hits(last,p,obstacles):
                    graph[last].append(p)
                    graph[p].append(last)
                last=p
    heap=[]
    for p,q in A:
        if q in graph and not hits(p,q,[corners(z) for z in boxes if z!=a]):
            heapq.heappush(heap,(200 if p in used else 0,q,p[0]==q[0],[p,q]))
    finish={q:p for p,q in B if not hits(p,q,[corners(z) for z in boxes if z!=b])}
    if any(q in graph and p not in used for q,p in finish.items()):finish={q:p for q,p in finish.items() if p not in used}
    visited=set()
    while heap:
        cost,p,vertical,points=heapq.heappop(heap)
        if (p,vertical) in visited:continue
        visited.add((p,vertical))
        if p in finish:
            points.append(finish[p])
            result=[]
            for v in points:
                if len(result)>1 and any(result[-2][i]==result[-1][i]==v[i] for i in (0,1)):result.pop()
                result.append(v)
            used.update(tuple(sorted((s,t))) for s,t in zip(points[1:-2],points[2:-1]))
            used.update([result[0],result[-1]])
            return result
        for q in graph[p]:
            vert=p[0]==q[0]
            dist=abs(p[0]-q[0])+abs(p[1]-q[1])
            extra=100 if tuple(sorted((p,q))) in used else 0
            heapq.heappush(heap,(cost+dist+extra+36*(vert!=vertical),q,vert,points+[q]))
    return []

def textwidth(s,sz):
    return sum(1.02 if unicodedata.east_asian_width(c) in 'WF' else 0.59 for c in s)*sz

def add(parent,tag,**kw):
    return E.SubElement(parent,tag,{k.replace('_','-'):str(v) for k,v in kw.items()})

def label(parent,x,y,s,size=18,**kw):
    add(parent,'text',x=x,y=y,font_size=size,fill='#17324a',font_family="Arial, sans-serif",**kw).text=s

def clash(a,b):
    return a[0]<b[0]+b[2] and b[0]<a[0]+a[2] and a[1]<b[1]+b[3] and b[1]<a[1]+a[3]

def segbox(p,q,pad=4):
    return (min(p[0],q[0])-pad,min(p[1],q[1])-pad,abs(q[0]-p[0])+2*pad,abs(q[1]-p[1])+2*pad)

def place_label(text,segs,W,H,obstacles,placed,size=15):
    """Place a one-line label beside a long segment; return (x,baseline,rect) or None."""
    tw,th=textwidth(text,size),size*1.2
    for off in (7,12,18,26,36,50):
        for p,q in segs:
            horiz,vert=abs(p[1]-q[1])<1e-6,abs(p[0]-q[0])<1e-6
            if horiz and abs(q[0]-p[0])>=tw+2*off+6:
                for f in (0.5,0.35,0.65,0.25,0.75):
                    cx=p[0]+(q[0]-p[0])*f
                    for side in (-1,1):
                        top=p[1]+side*off-(th if side<0 else 0)
                        r=(cx-tw/2,top,tw,th)
                        if r[0]>=8 and r[1]>=64 and r[0]+r[2]<=W-8 and r[1]+r[3]<=H-52 and not any(clash(r,o) for o in obstacles) and not any(clash(r,o) for o in placed):
                            return cx-tw/2,top+size*0.82,r
            if vert and abs(q[1]-p[1])>=th+2*off+6:
                for f in (0.5,0.35,0.65,0.25,0.75):
                    cy=p[1]+(q[1]-p[1])*f
                    for side in (-1,1):
                        x=p[0]+side*off-(tw if side<0 else 0)
                        r=(x,cy-th/2,tw,th)
                        if r[0]>=8 and r[1]>=64 and r[0]+r[2]<=W-8 and r[1]+r[3]<=H-52 and not any(clash(r,o) for o in obstacles) and not any(clash(r,o) for o in placed):
                            return x,cy+size*0.42,r
    return None

def mark(layer,pts,kind):
    ink={'plain':'#546479','arrow':'#006e71','stop':'#ae4d26','dashed':'#664ea5'}[kind]
    if kind=="dashed":
        for (x,y),(u,v) in zip(pts,pts[1:]):
            length=abs(u-x)+abs(v-y)
            if not length:continue
            for z in range(0,int(length),13):
                a,b=z/length,min(1,(z+8)/length)
                add(layer,'line',x1=x+(u-x)*a,y1=y+(v-y)*a,x2=x+(u-x)*b,y2=y+(v-y)*b,stroke=ink,stroke_width=2.6)
    else:
        add(layer,'polyline',points=' '.join('%g,%g'%p for p in pts),fill='none',stroke=ink,stroke_width=2.6)
    (x,y),(u,v)=pts[-1],pts[-2]
    dx,dy=(x>u)-(x<u),(y>v)-(y<v)
    if kind=='stop':add(layer,'line',x1=x+8*dy,x2=x-8*dy,y1=y+8*dx,y2=y-8*dx,stroke=ink,stroke_width=4)
    if kind in ('arrow','dashed'):
        add(layer,'polygon',points='%g,%g %g,%g %g,%g'%(x,y,x-12*dx+6*dy,y-12*dy-6*dx,x-12*dx-6*dy,y-12*dy+6*dx),fill=ink)

def make(spec,out):
    W,H=spec.get("width",1000),spec.get("height",460)
    issues=[]
    nodes={n['id']:n for n in spec["nodes"]}
    allitems=spec['nodes']+spec['edges']
    refs={obj['id']:obj.get("ref") for obj in allitems}
    if len(refs)!=len(allitems):raise ValueError("node and edge IDs must be unique")
    issues.extend('Missing source '+key for key,val in refs.items() if not val)
    boxes=[n['box'] for n in nodes.values()]
    for a,b in combinations(boxes,2):
        l,t,r,d=corners(a,4)
        x,y,u,v=corners(b,4)
        if l<u and x<r and t<v and y<d:issues.append("Overlapping or crowded boxes")
    root=E.Element('svg',xmlns="http://www.w3.org/2000/svg",width=str(W),height=str(H),viewBox=f"0 0 {W} {H}")
    add(root,"rect",x=0,y=0,width=W,height=H,fill="white")
    label(root,26,41,spec['title'],25,id="heading",font_weight=700)
    if textwidth(spec['title'],25)>W-52:issues.append('Title width')
    paths=add(root,'g',id='paths')
    used=set()
    routes={}
    for e in spec['edges']:
        a,b=e['src'],e['dst']
        pts=route(nodes[a]['box'],nodes[b]['box'],boxes,W,H,used) if a!=b and a in nodes and b in nodes else []
        if not pts:
            issues.append('Route manually '+e['id'])
            continue
        routes[e['id']]=pts
        layer=add(paths,'g',id='edge-'+e['id'],data_ref=e.get('ref',''),data_src=a,data_dst=b,data_kind=e['kind'])
        mark(layer,pts,e['kind'])
        if e['kind'] not in spec.get('legend',{}):issues.append("Missing legend "+e['kind'])
    label_obstacles=[(x-5,y-5,w+10,h+10) for x,y,w,h in boxes]
    for pts in routes.values():
        for s,t in zip(pts,pts[1:]):label_obstacles.append(segbox(s,t,3.5))
        for p in (pts[0],pts[-1]):label_obstacles.append((p[0]-14,p[1]-14,28,28))
    label_obstacles.extend([(0,0,W,62),(0,H-52,W,52)])
    label_layer=add(root,'g',id='edge-labels')
    placed,label_records=[],[]
    for e in spec['edges']:
        raw=e.get('label')
        text=str(raw).replace('\r',' ').replace('\n',' ').strip() if raw is not None else ''
        if not text:continue
        pts=routes.get(e['id'],[])
        segs=sorted(((pts[i],pts[i+1]) for i in range(len(pts)-1)),key=lambda s:abs(s[0][0]-s[1][0])+abs(s[0][1]-s[1][1]),reverse=True)
        got=place_label(text,segs,W,H,label_obstacles,placed)
        if got:
            x,base,r=got
            label(label_layer,x,base,text,15,id='edge-label-'+e['id'],data_edge=e['id'])
            placed.append(r)
            label_records.append(dict(edge=e['id'],edge_id=e['id'],text=text,rect=[round(v,1) for v in r],status='placed'))
        else:
            label_records.append(dict(edge=e['id'],edge_id=e['id'],text=text,rect=None,status='partial'))
            issues.append('Label partial '+e['id'])
    for key,n in nodes.items():
        x,y,w,h=n['box']
        if x<12 or y<65 or w<30 or h<30 or x+w>W-12 or y+h>H-54:issues.append('Bounds '+key)
        item=add(root,'g',id='node-'+key,data_ref=n.get('ref',''))
        add(item,'rect',id='box-'+key,x=x,y=y,width=w,height=h,rx=8,fill=n.get('fill','#edf5f6'),stroke='#326776',stroke_width=1.6)
        lines=n['label'].splitlines()
        if len(lines)*23>h-8 or any(textwidth(v,18)>w-16 for v in lines):issues.append('Fit '+key)
        for j,s in enumerate(lines):
            label(item,x+(w-textwidth(s,18))/2,y+h/2+6+(j-(len(lines)-1)/2)*23,s,id='label-'+key+'-'+str(j))
    x=26
    for kind,s in spec.get('legend',{}).items():
        sample=add(root,'g',id='legend-'+kind,data_kind=kind)
        mark(sample,[(x,H-29),(x+38,H-29)],kind)
        label(sample,x+49,H-24,s,16,id='legend-text-'+kind)
        x+=textwidth(s,16)+86
    if x-20>W:issues.append('Legend width')
    # A ledger from the input is available for independent comparison after editing.
    ledger=[]
    for key,n in nodes.items():
        ledger.append(dict(id='box-'+key,ref=n.get("ref"),parent='node-'+key,attrs={'fill':n.get("fill","#edf5f6")}))
        for j,t in enumerate(n["label"].splitlines()):
            ledger.append(dict(id=f'label-{key}-{j}',ref=n.get('ref'),parent='node-'+key,text=t))
    for edge in spec['edges']:
        kind=edge['kind']
        ledger.append(dict(id='edge-'+edge['id'],ref=edge.get('ref'),parent='paths',
                          attrs={'data-src':edge['src'],'data-dst':edge['dst'],'data-kind':kind}))
        if kind in spec.get('legend',{}):
            ledger.append(dict(id='legend-text-'+kind,ref=edge.get('ref'),text=spec['legend'][kind]))
    for rec in label_records:ledger.append(dict(id='edge-label-'+rec['edge_id'],text=rec['text'],ref=refs.get(rec['edge_id'])))
    out.mkdir(exist_ok=True,parents=True)
    (out/'links.json').write_text(json.dumps(ledger,ensure_ascii=False,indent=2),encoding='utf8')
    E.ElementTree(root).write(out/'scene.svg',encoding='utf-8',xml_declaration=True)
    report=dict(status='partial' if issues else 'ok',issues=issues,refs=refs,routes=routes,labels=label_records,svg_sha256=hashlib.sha256((out/'scene.svg').read_bytes()).hexdigest())
    (out/'scene-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print(report['status'],issues)
    return int(bool(issues))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument('plan',type=Path)
    parser.add_argument('out',type=Path)
    a=parser.parse_args()
    raise SystemExit(make(json.loads(a.plan.read_text(encoding='utf8')),a.out))
