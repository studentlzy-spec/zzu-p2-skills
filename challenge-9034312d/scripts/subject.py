"""Named ports, branch topology, step order and explicitly conditional returns."""
from collections import defaultdict,Counter
def check(s,issues):
    nodes={n['id']:n for n in s['nodes']}
    steps={k:n['step'] for k,n in nodes.items() if 'step' in n}
    if len(set(steps.values()))!=len(steps):issues.append('duplicate step number, distinguish parallel branches')
    links=defaultdict(list);incoming=defaultdict(list)
    ports={};cycles=[];forward=defaultdict(list)
    for e in s['edges']:
        k,a,b=e['id'],e['src'],e['dst']
        links[a].append(k);incoming[b].append(k)
        if e.get('relation') in ('feedback','return'):
            if not e.get('condition') and not e.get('label'):issues.append('specify return criterion or mark unknown '+k)
            cycles.append(dict(id=k,source=a,target=b,condition=e.get('condition',e.get('label'))))
        elif e.get('relation') in ('precedes','stage'):
            forward[a].append(b)
            if all(type(steps.get(j)) is int for j in (a,b)) and steps[b]<=steps[a]:issues.append('step direction '+k)
        for side,node,direction in [('src',a,'out'),('dst',b,'in')]:
            field=side+'_port'
            opts=nodes.get(node,{}).get('ports',{})
            if field not in e and not opts:continue
            code=e.get(field)
            port=opts.get(code)
            if not port:issues.append('missing or unknown '+field+' on '+k);continue
            if port.get('direction') not in (direction,'both'):issues.append('port direction mismatch '+k)
            if port.get('side')!=e.get(side+'_side'):issues.append('wrong interface side '+k)
            if port.get('stream') and e.get('stream')!=port['stream']:issues.append('flow type mismatch '+k)
            key=node+'.'+code
            ports.setdefault(key,[]).append(k)
            if len(ports[key])>port.get('capacity',1):issues.append('port capacity exceeded '+key)
    visiting=set();seen=set()
    def visit(k):
        if k in visiting:issues.append('cycle in precedence, isolate a supported return '+k);return
        if k in seen:return
        visiting.add(k)
        for z in forward[k]:visit(z)
        visiting.remove(k);seen.add(k)
    for node in nodes:visit(node)
    counts=Counter(n.get('component') for n in nodes.values() if n.get('component'))
    required=s.get('must_include',{})
    for k,v in required.get('components',{}).items():
        if counts[k]!=v:issues.append('component count mismatch '+k)
    for k,v in required.get('steps',{}).items():
        if steps.get(k)!=v:issues.append('step number mismatch '+k)
    for k,expected in required.get('outlets',{}).items():
        if set(links[k])!=set(expected):issues.append('split or outlet mismatch '+k)
    for k,expected in required.get('inlets',{}).items():
        if set(incoming[k])!=set(expected):issues.append('merge or inlet mismatch '+k)
    for n in s['nodes']:
        if n.get('stage') and not all(n['stage'].get(f) for f in ('goal','method','input','output')):
            issues.append('incomplete stage '+n['id'])
    return dict(ports=ports,steps=steps,components=dict(counts),outgoing=dict(links),incoming=dict(incoming),
                returns=cycles,precedence=dict(forward),isolated=[k for k in nodes if not links[k] and not incoming[k]])
