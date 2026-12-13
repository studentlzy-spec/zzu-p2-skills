"""Bind the workorder to a graph, then read back visible geometry from the exported source."""
import csv,json,re,hashlib,copy,math
from pathlib import Path
from itertools import combinations
import scene,geometry,bindings

def read_table(root,name):
    fn=(root/name).resolve()
    if root.resolve() not in fn.parents:raise ValueError('table outside input')
    with fn.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f,delimiter='\t' if fn.suffix.lower()=='.tsv' else ',')
        fields=reader.fieldnames or []
        if len(set(fields))!=len(fields) or not fields:raise ValueError('check table header')
        return list(reader),hashlib.sha256(fn.read_bytes()).hexdigest()

def prepare(s,root,errors):
    """A table can drive labels, quantities, classes and legend; exact strings survive reruns."""
    if s.get('source_svg'):return
    tab=s.get('node_table')
    if tab:
        rows,digest=read_table(root,tab['file'])
        if tab.get('sha256') and tab['sha256']!=digest:errors.append('Unapproved change to node table')
        cols=tab.get('columns',{})
        val=lambda row,k:row.get(cols.get(k,k),'')
        index={}
        for i,row in enumerate(rows,1):
            k=val(row,'id')
            if not k or k in index:raise ValueError('ambiguous node table key '+str(k))
            index[k]=(i,row)
        for n in s['nodes']:
            key=n.get('row_id',n['id'])
            if key not in index:
                if n.get('table_exempt_reason') and n.get('ref'):continue
                errors.append('unmapped or repeated table key '+key)
                continue
            i,r=index.pop(key)
            txt=val(r,'label')
            if not txt:raise ValueError('Missing label in row '+str(i))
            v,u=val(r,'value'),val(r,'unit')
            if bool(v)!=bool(u):errors.append(key+' incomplete quantity, specify a dimensionless unit explicitly if applicable')
            if n.get('amount') is not None and (str(n['amount'])!=v or n.get('unit')!=u):
                errors.append(key+' source quantity or unit differs')
            if n.get('class') and n.get('class')!=val(r,'class'):errors.append(key+' table class differs')
            if val(r,'class'):n['class']=val(r,'class')
            if n.get('ref'):n['identity_ref']=n['ref']
            n['source_cell']=dict(row=i,row_id=key,label=txt,value=v,unit=u,category=val(r,'class'),sha256=digest)
            n.update(label=txt+('\n'+v+' '+u if v else ''),ref='cell-'+key)
            s.setdefault('citations',[]).append(dict(id=n['ref'],file=tab['file'],locator='record '+str(i),
                sha256=digest,observation='Exact table record read by key',record=r,record_id=key))
        if index and not tab.get('excluded_reason'):errors.append('Unused rows '+str(list(index)))
    for n in s['nodes']:
        if n.get('class'):n['fill']=s['classes'][n['class']]['fill']
        if n.get('step') is not None:n['label']=str(n['step'])+'  '+n['label']
    for e in s['edges']:
        if 'kind' not in e:e['kind']=s.get('encoding',{}).get(e.get('relation'))
        if e.get('kind') not in ('arrow','plain','dashed','stop','transfer','modify','recruit','assoc'):raise ValueError('specify relation and encoding on '+e['id'])

def validate(s,errors):
    nodes={n['id']:n for n in s['nodes']}
    edges=s['edges']
    by_id={e['id']:e for e in edges}
    if len(nodes)!=len(s['nodes']) or len(by_id)!=len(edges):raise ValueError('duplicate node or edge')
    expected=s.get('must_include',{})
    for name,actual in [('nodes',nodes),('edges',by_id)]:
        for key in set(expected.get(name,[]))-actual.keys():errors.append('missing '+name+' '+key)
        if expected.get(name+'_count',len(actual))!=len(actual):errors.append('wrong '+name+' count')
    for k,v in expected.get('labels',{}).items():
        if v not in nodes.get(k,{}).get('label',''):errors.append('incorrect label/value '+k)
    for edge_id,contract in expected.get('connections',{}).items():
        for field,val in contract.items():
            if by_id.get(edge_id,{}).get(field)!=val:errors.append(edge_id+' violates source '+field)
    for k,n in nodes.items():
        if not n.get('label','').strip():errors.append('empty label '+k)
    if set(s.get('legend',{}))!={e['kind'] for e in edges}:errors.append('legend differs from used line types')
    classes=s.get('classes',{})
    if {n['class'] for n in nodes.values() if n.get('class')}!=set(classes):errors.append('class key and node categories disagree')
    if len({v['fill'].lower() for v in classes.values()})!=len(classes):errors.append('categories share a fill')
    for edge in edges:
        rel=edge.get('relation','')
        kind=edge['kind']
        if not rel:errors.append('specify meaning of '+edge['id'])
        if s.get('encoding',{}).get(rel,kind)!=kind:errors.append('inconsistent encoding '+edge['id'])
        if rel in ('inhibit','inhibition','negative') and kind!='stop':errors.append('inhibition needs T-bar '+edge['id'])
        if rel in ('association','undirected','binding') and kind not in ('plain','assoc'):errors.append('undirected link has arrow '+edge['id'])
        if rel in ('activate','activation','flow','transfer','feedback','signal','precedes','return') and kind not in ('arrow','dashed'):
            errors.append('directed link missing head '+edge['id'])
        if rel in ('contains','inside','member'):errors.append('represent containment with group.members')
    seen=set()
    for p in s.get('groups',[]):
        x,y,w,h=p['box']
        if x<0 or y<(80 if classes else 56) or x+w>s.get('width',1000) or y+h>s.get('height',460)-52:
            errors.append('panel bounds '+p['id'])
        if scene.textwidth(p['label'],17)>w-25:errors.append('panel text too wide '+p['id'])
        if seen.intersection(p['members']) or not set(p['members'])<=nodes.keys():errors.append('ambiguous members '+p['id'])
        seen.update(p['members'])
        for key,n in nodes.items():
            a,b,c,d=n['box']
            if key in p['members']:
                if not (x+5<=a and y+32<=b and a+c<=x+w-5 and b+d<=y+h-5):errors.append('outside parent '+key)
            elif scene.clash(n['box'],p['box']):errors.append('unrelated node within panel '+key)
    for p,q in combinations(s.get('groups',[]),2):
        if scene.clash(p['box'],q['box']):errors.append('overlapping panels '+p['id']+' '+q['id'])

def layout(s,src,errors):
    validate(s,errors)
    import subject
    semantics=subject.check(s,errors)
    job=src.parent/'render'
    scene.make(s,job)
    audit=json.loads((job/'scene-audit.json').read_text(encoding='utf8'))
    errors.extend(audit['issues'])
    links=json.loads((job/'links.json').read_text(encoding='utf8'))
    src.write_bytes((job/'scene.svg').read_bytes())
    links.append(dict(id='heading',text=s['title'],ref=s['title_ref']))
    index={l['id']:l for l in links}
    for p in s.get('groups',[]):
        links.append(dict(id='panel-'+p['id'],text=p['label'],ref=p['ref']))
        for key in p['members']:links.append(dict(id='node-'+key,parent='group-'+p['id'],ref=p['ref']))
    for n in s['nodes']:
        if n.get('class'):
            cat=n['class'];row=s['classes'][cat]
            index['box-'+n['id']]['legend_id']='swatch-'+cat
            links.append(dict(id='caption-'+cat,text=row['label'],ref=row.get('ref',n['ref'])))
    return dict(bindings=links,relations=s['edges'],semantics=semantics,ports=audit['ports'],
                nodes=s['nodes'],groups=s.get('groups',[]),requirements=s.get('must_include',{}))

def points(el):
    xy=[float(v) for v in re.split(r'[\s,]+',el.get('points','').strip())]
    if len(xy)%2 or not all(map(math.isfinite,xy)):raise ValueError('invalid polyline coordinates')
    return list(zip(xy[::2],xy[1::2]))

def readback(svg,s,errors):
    idx={e.get('id'):e for e in bindings.parse(svg).iter() if e.get('id')}
    boxes={};routes={}
    for n in s.get('nodes',[]):
        k=n['id'];r=idx[n.get('box_id','box-'+k)]
        boxes[k]=[float(r.get(field,0)) for field in ('x','y','width','height')]
        if n.get('box') and boxes[k]!=n['box']:errors.append('box changed '+k)
        if any(x.get('transform') for x in (r,*r.iterancestors())):errors.append('inspect transformed box '+k)
    for e in s.get('edges',[]):
        key=e['id'];k=e['kind']
        wire=idx[e.get('wire_id','edge-'+key+'-wire')]
        path=routes[key]=points(wire)
        if any(x.get('transform') for x in (wire,*wire.iterancestors())):errors.append('inspect transformed route '+key)
        if e.get('wire_id'):continue
        layer=wire.getparent()
        legend=idx['legend-'+k+'-wire']
        for field in ('stroke','stroke-dasharray','stroke-width'):
            if wire.get(field)!=legend.get(field):errors.append('wire and legend differ '+key+' '+field)
        required_dash={'assoc':'3 4','dashed':'8 5','recruit':'10 3 2 3'}.get(k)
        if wire.get('stroke-dasharray')!=required_dash:errors.append('line pattern '+key)
        circles=layer.findall('{*}circle')
        if len(circles)!=int(k=='recruit'):errors.append('incorrect ring '+key)
        if k=='recruit' and circles:
            cx,cy=map(float,[circles[0].get('cx'),circles[0].get('cy')])
            tip,prior=path[-1],path[-2]
            if any(abs(v-(a-17*((a>b)-(a<b))))>.1 for v,a,b in zip((cx,cy),tip,prior)) or float(circles[0].get('r'))!=4:
                errors.append('misplaced recruitment marker '+key)
        tips=layer.findall('{*}polygon');bars=layer.findall('{*}line')
        if len(tips)!=int(k in ('arrow','dashed','recruit','transfer','modify')) or len(bars)!=int(k=='stop'):errors.append('wrong end symbol '+key)
        x,y=path[-1];u,v=path[-2]
        if tips:
            head=points(tips[0])
            if head[0]!=(x,y) or any((x-a)*(x-u)+(y-b)*(y-v)<=0 for a,b in head[1:]):errors.append('reversed tip '+key)
        if tips and len(head)!=(4 if k=='modify' else 3):errors.append('wrong head geometry '+key)
        if len(layer.findall('{*}polyline'))!=(2 if k=='transfer' else 1):errors.append('wrong transport chevron '+key)
        if bars:
            a,b,c,d=[float(bars[0].get(f)) for f in ('x1','y1','x2','y2')]
            if (a+c,b+d)!=(2*x,2*y) or (c-a)*(x-u)+(d-b)*(y-v)!=0 or (a,b)==(c,d):errors.append('incorrect T-bar '+key)
    if s.get("nodes") and not s.get("source_svg"):
        import subject
        subject.visual(idx,s,boxes,errors)
    issues=geometry.audit(boxes,s.get('edges',[]),routes)
    errors.extend(issues)
    return dict(boxes=boxes,routes=routes,issues=issues,scope='orthogonal SVG in common coordinates' if boxes else 'foreign source: verify endpoint shapes and transforms visually')
