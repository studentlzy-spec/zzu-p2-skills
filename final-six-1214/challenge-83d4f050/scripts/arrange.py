"""Deterministic layout selection. Reorder peers only, never biological relations."""
from copy import deepcopy
from itertools import combinations
from layout import plan, connectors, center

def segments(paths):
    return [(key,a,b) for key,line in paths.items() for a,b in zip(line,line[1:])]

def costs(paths, labels, edges, notes):
    lines=segments(paths)
    crossings=set()
    shared=set()
    for (i,a,b),(j,c,d) in combinations(lines,2):
        if i==j:continue
        u,v=sorted((i,j))
        horizontal=a[1]==b[1]
        if horizontal==(c[1]==d[1]):
            k=int(horizontal)
            if abs(a[k]-c[k])>.1:continue
            m=1-k
            lo=max(min(a[m],b[m]),min(c[m],d[m]))
            hi=min(max(a[m],b[m]),max(c[m],d[m]))
            if hi-lo>2:shared.add((u,v))
        else:
            h,l,s,t=(a,b,c,d) if horizontal else (c,d,a,b)
            if min(h[0],l[0])<s[0]<max(h[0],l[0]) and min(s[1],t[1])<h[1]<max(s[1],t[1]):
                crossings.add((u,v,round(s[0],2),round(h[1],2)))
    return dict(missing=len(edges)-len(paths),unplaced_labels=sum(bool(e.get('label')) and e['id'] not in labels for e in edges),
                warnings=len(notes),shared_segments=len(shared),crossings=len(crossings),
                turns=sum(max(0,len(x)-2) for x in paths.values()),
                length=round(sum(abs(a[0]-b[0])+abs(a[1]-b[1]) for _,a,b in lines),1))

def arrange(spec,notes):
    edges=spec['edges']
    def attempt(data,label):
        warnings=[]
        w,h,boxes,tags=plan(data,warnings)
        paths,labels=connectors(data['edges'],boxes,tags,w,h,warnings)
        m=costs(paths,labels,edges,warnings)
        return {'trial':label,'metrics':m,'warnings':warnings,'data':data,
                'geometry':(w,h,boxes,tags,paths,labels)}
    first=attempt(spec,'input order')
    attempts=[first]
    nodes=spec['nodes']
    locked=(spec.get('lock_layout') or any(n.get('pos') or 'row' in n or 'col' in n for n in nodes)
            or any(g.get('rect') for g in spec.get('groups',[])) or any(e.get('route') for e in edges))
    # Do not move explicitly placed objects. Try two local sweeps on small graphs.
    if not locked and 2<len(nodes)<=36 and 1<len(edges)<=52:
        boxes=first['geometry'][2]
        bands=bool(spec.get('groups'))
        adjacent={n['id']:[] for n in nodes}
        for e in edges:
            u,v=e['from'],e['to']
            adjacent[u].append(v);adjacent[v].append(u)
        sections={}
        for n in nodes:
            x,y=center(boxes[n['id']])
            key=n['_lane'] if bands else round(x,3)
            sections.setdefault(key,[]).append(n['id'])
        coords={i:center(box)[0 if bands else 1] for i,box in boxes.items()}
        order=[n['id'] for n in nodes]
        prior={tuple(order)}
        for direction in (1,-1,1):
            for key in list(sections)[::direction]:
                ids=sections[key]
                if len(ids)<2:continue
                def bary(i):
                    peers=[coords[o] for o in adjacent[i] if o not in ids]
                    return sum(peers)/len(peers) if peers else coords[i]
                slots=sorted(coords[i] for i in ids)
                ids.sort(key=bary)
                coords.update(zip(ids,slots))
                offsets=[j for j,i in enumerate(order) if i in ids]
                for j,i in zip(offsets,ids):order[j]=i
            if tuple(order) in prior:continue
            prior.add(tuple(order))
            trial=deepcopy(spec)
            lookup={n['id']:n for n in trial['nodes']}
            trial['nodes']=[lookup[i] for i in order]
            attempts.append(attempt(trial,'align peers '+str(len(attempts))))
    def rank(t):
        m=t['metrics']
        return m['missing'],m['unplaced_labels'],m['warnings'],m['shared_segments'],m['crossings'],m['turns'],m['length']
    best=min(attempts,key=rank)
    if best is not first:
        for key in ('nodes','groups'):
            updated={obj['id']:obj for obj in best['data'].get(key,[])}
            for item in spec.get(key,[]):item.update({k:v for k,v in updated[item['id']].items() if k.startswith('_')})
    notes.extend(best['warnings'])
    record=dict(locked=bool(locked),chosen=best['trial'],tested=[dict(name=t['trial'],**t['metrics']) for t in attempts])
    return (*best['geometry'],record)
