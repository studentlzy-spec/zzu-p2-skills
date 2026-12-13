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

SIDES=('left','right','top','bottom')

def ports(b):
    l,t,r,d=corners(b)
    for x,y,dx,dy in [(r,(t+d)/2,1,0),(l,(t+d)/2,-1,0),((l+r)/2,t,0,-1),((l+r)/2,d,0,1)]:
        yield (x,y),(x+dx*15,y+dy*15)

def side_port(b,side):
    l,t,r,d=corners(b)
    x,y,dx,dy={'right':(r,(t+d)/2,1,0),'left':(l,(t+d)/2,-1,0),'top':((l+r)/2,t,0,-1),'bottom':((l+r)/2,d,0,1)}[side]
    return (x,y),(x+dx*15,y+dy*15)

def side_of(b,p):
    return min(SIDES,key=lambda s:abs(side_port(b,s)[0][0]-p[0])+abs(side_port(b,s)[0][1]-p[1]))

def crosses(p,q,a,b):
    # Includes a shared bend or a length of superimposed line.
    return all(max(min(p[i],q[i]),min(a[i],b[i])) <= min(max(p[i],q[i]),max(a[i],b[i])) for i in (0,1))

def route(a,b,boxes,W,H,used,a_side=None,b_side=None,prior=(),clearance=15):
    def penalty(p,q):
        return (W+H)*3 if any(crosses(p,q,s,t) for s,t in prior) else 0
    obstacles=[corners(box,12) for box in boxes]
    A=list(ports(a)) if a_side is None else [side_port(a,a_side)]
    B=list(ports(b)) if b_side is None else [side_port(b,b_side)]
    if clearance!=15:
        def extend(pair):
            (x,y),(u,v)=pair
            return (x,y),(x+(u-x)*clearance/15,y+(v-y)*clearance/15)
        A=list(map(extend,A));B=list(map(extend,B))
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
            heapq.heappush(heap,((200 if p in used else 0)+penalty(p,q),q,p[0]==q[0],[p,q]))
    finish={q:p for p,q in B if not hits(p,q,[corners(z) for z in boxes if z!=b])}
    if any(q in graph and p not in used for q,p in finish.items()):finish={q:p for q,p in finish.items() if p not in used}
    clean={q:p for q,p in finish.items() if q in graph and not penalty(q,p)}
    if b_side is None and clean:finish=clean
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
            heapq.heappush(heap,(cost+dist+extra+penalty(p,q)+36*(vert!=vertical),q,vert,points+[q]))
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
    ink={'assoc':'#4f647e','plain':'#546479','arrow':'#006e71','stop':'#ae4d26','dashed':'#664ea5','transfer':'#225990','modify':'#84559c','recruit':'#9d5c22'}[kind]
    pattern={'assoc':'3 4','dashed':'8 5','recruit':'10 3 2 3'}.get(kind)
    style={'stroke_dasharray':pattern} if pattern else {}
    add(layer,'polyline',points=' '.join('%g,%g'%p for p in pts),fill='none',stroke=ink,stroke_width=2.6,
        stroke_linejoin="round",id=layer.get("id")+"-wire",**style)
    (x,y),(u,v)=pts[-1],pts[-2]
    dx,dy=(x>u)-(x<u),(y>v)-(y<v)
    if kind=='stop':add(layer,'line',x1=x+8*dy,x2=x-8*dy,y1=y+8*dx,y2=y-8*dx,stroke=ink,stroke_width=4)
    if kind in ('modify','transfer','recruit'):
        def loc(back,side):return (x-back*dx+side*dy,y-back*dy-side*dx)
        def line(pairs):return ' '.join('%g,%g'%loc(*p) for p in pairs)
        if kind=='modify':
            add(layer,'polygon',points=line([(0,0),(8,6),(16,0),(8,-6)]),fill=ink)
        else:
            add(layer,'polygon',points=line([(0,0),(10,6),(10,-6)]),fill=ink)
            if kind=='recruit':
                cx,cy=loc(17,0)
                add(layer,'circle',cx=cx,cy=cy,r=4,fill='white',stroke=ink,stroke_width=2)
            if kind=='transfer':
                add(layer,'polyline',points=line([(19,6),(11,0),(19,-6)]),fill='none',stroke=ink,stroke_width=2.5)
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
    for panel in spec.get("groups",[]):
        x,y,w,h=panel["box"]
        g=add(root,"g",id="group-"+panel["id"],data_ref=panel["ref"])
        add(g,"rect",x=x,y=y,width=w,height=h,rx=12,fill="#f7f9fb",stroke="#98aebd",stroke_width=1.3)
        if "axis_x" in panel:
            xx=panel["axis_x"]
            for i,shift in enumerate((-4,4)):
                add(g,"line",id="boundary-"+panel["id"]+"-"+str(i),x1=xx+shift,y1=y+35,x2=xx+shift,y2=y+h-8,stroke="#b09a5c",stroke_width=3)
        label(g,x+14,y+24,panel["label"],17,id="panel-"+panel["id"],font_weight=700)
    parents={m:"group-"+g["id"] for g in spec.get("groups",[]) for m in g["members"]}
    add(root,"rect",x=0,y=12,width=7,height=34,fill="#006e71")
    add(root,"line",x1=24,x2=W-24,y1=H-51,y2=H-51,stroke="#cbd8e1",stroke_width=1)
    label(root,26,41,spec['title'],25,id="heading",font_weight=700)
    if textwidth(spec['title'],25)>W-52:issues.append('Title width')
    paths=add(root,'g',id='paths')
    used=set()
    routes={}
    audit_ports={}
    headers=([[4,50,W-8,22]] if spec.get("classes") else [])+[[p["box"][0]+2,p["box"][1]+2,28+textwidth(p["label"],17),26] for p in spec.get("groups",[])]
    for e in spec['edges']:
        a,b=e['src'],e['dst']
        src_side,dst_side=e.get('src_side'),e.get('dst_side')
        reason=None
        if a not in nodes or b not in nodes:reason='missing node '+str(a if a not in nodes else b)
        elif src_side is not None and src_side not in SIDES:reason='invalid src_side %r'%src_side
        elif dst_side is not None and dst_side not in SIDES:reason='invalid dst_side %r'%dst_side
        elif a==b:reason='unreachable route'
        prior=[(u,v) for path in routes.values() for u,v in zip(path,path[1:])]
        pts=[] if reason else route(nodes[a]['box'],nodes[b]['box'],boxes+headers,W,H,used,src_side,dst_side,prior,e.get("clearance",15))
        if reason or not pts:
            issues.append('Route manually '+e['id']+': '+(reason or 'unreachable route'))
            continue
        if any(crosses(u,v,s,t) for u,v in zip(pts,pts[1:]) for s,t in prior):
            issues.append('Check crossing or shared port on '+e['id'])
        routes[e['id']]=pts
        audit_ports[e['id']]={'src_side':side_of(nodes[a]['box'],pts[0]),
                              'dst_side':side_of(nodes[b]['box'],pts[-1]),
                              'src_point':list(pts[0]),'dst_point':list(pts[-1])}
        layer=add(paths,'g',id='edge-'+e['id'],data_ref=e.get('ref',''),data_src=a,data_dst=b,data_kind=e['kind'])
        mark(layer,pts,e['kind'])
        if e['kind'] not in spec.get('legend',{}):issues.append("Missing legend "+e['kind'])
    label_obstacles=[(x-5,y-5,w+10,h+10) for x,y,w,h in boxes+headers]
    for g in spec.get("groups",[]):
        x,y,w,h=g['box']
        label_obstacles.extend([(x-3,y-3,w+6,6),(x-3,y+h-3,w+6,6),(x-3,y,6,h),(x+w-3,y,6,h)])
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
        parent=next((obj for obj in root if obj.get('id')==parents.get(key,'-')),root)
        item=add(parent,'g',id='node-'+key,data_ref=n.get('ref',''))
        add(item,'rect',id='box-'+key,x=x,y=y,width=w,height=h,rx=8,fill=n.get('fill','#edf5f6'),stroke='#326776',stroke_width=1.6)
        if n.get('entity_type'):
            item.set('data-type',n['entity_type'])
            item.set('data-state',n.get('state',''))
            item.set('data-compartment',n.get('compartment',''))
            cell=item.find('rect')
            cell.set('rx',{'gene':'2','protein':'22','complex':'10','family':'10','cell':'28'}.get(n['entity_type'],'8'))
            if n.get("entity_type")=="complex":
                add(item,'rect',x=x+4,y=y+4,width=w-8,height=h-8,rx=7,fill='none',stroke='#326776',stroke_width=1.2)
        if n.get('symbol'):
            from symbols import draw
            draw(item,n['symbol'],x+29,y+h/2,key)
            x+=52;w-=52
        lines=n['label'].splitlines()
        if len(lines)*23>h-8 or any(textwidth(v,18)>w-16 for v in lines):issues.append('Fit '+key)
        for j,s in enumerate(lines):
            label(item,x+w/2,y+h/2+6+(j-(len(lines)-1)/2)*23,s,text_anchor='middle',id='label-'+key+'-'+str(j),
                  font_style="italic" if j==0 and n.get("italic") else "normal")
    if spec.get("classes"):
        cx=26
        for cat,row in spec["classes"].items():
            group=add(root,"g",id="category-"+cat)
            add(group,"rect",id="swatch-"+cat,x=cx,y=55,width=18,height=13,rx=2,
                stroke="#326776",fill=row["fill"])
            label(group,cx+26,67,row["label"],15,id="caption-"+cat)
            cx+=textwidth(row["label"],15)+56
        if cx-18>W:issues.append("Class key width")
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
    if spec.get("width_mm"):
        root.set("width",str(spec["width_mm"])+"mm")
        root.set("height",str(spec["width_mm"]*H/W)+"mm")
    if spec.get("font"):
        for t in root.iter("text"):t.set("font-family",spec["font"])
    E.ElementTree(root).write(out/'scene.svg',encoding='utf-8',xml_declaration=True)
    report=dict(status='partial' if issues else 'ok',issues=issues,refs=refs,routes=routes,ports=audit_ports,labels=label_records,svg_sha256=hashlib.sha256((out/'scene.svg').read_bytes()).hexdigest())
    (out/'scene-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print(report['status'],issues)
    return int(bool(issues))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument('plan',type=Path)
    parser.add_argument('out',type=Path)
    a=parser.parse_args()
    raise SystemExit(make(json.loads(a.plan.read_text(encoding='utf8')),a.out))
