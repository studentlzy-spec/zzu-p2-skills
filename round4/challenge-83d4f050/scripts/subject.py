"""Verify a user-supplied, non-sensitive illustration. No inference of experimental mechanisms."""
from collections import defaultdict
from pathlib import Path
import json,re
from hashlib import sha256

GLYPH={'binding':'plain','association':'assoc','activation':'arrow','inhibition':'stop',
       'modification':'modify','transport':'transfer','recruitment':'recruit','proposed':'dashed'}

def normalize(s,root,issues):
    """A matched source or panel reference is still not proof of causation."""
    if s.get('requirements_file'):
        file=(root/s['requirements_file']).resolve()
        if root.resolve() not in file.parents:raise ValueError('requirements outside input')
        required=json.loads(file.read_text(encoding='utf-8-sig'))
        if s.get('must_include') and s['must_include']!=required:issues.append('independent checklist differs')
        s['must_include']=required
        s.setdefault('citations',[]).append(dict(id='checklist',file=s['requirements_file'],
            locator='independent workorder checklist',observation='Verified file read',sha256=sha256(file.read_bytes()).hexdigest()))
    for e in s['edges']:
        rel=e['relation']
        if rel not in GLYPH:raise ValueError('define a supported visual meaning and put exact term in label: '+rel)
        e.setdefault('kind',GLYPH[rel])
        if e['kind']!=GLYPH[rel]:issues.append('sign mismatch '+e['id'])
        if e['kind'] in ('transfer','modify','recruit'):e.setdefault('clearance',26)
        if rel=='modification' and not e.get('label'):issues.append('give the exact sourced modification label')
        if not e.get('basis'):issues.append('missing edge justification '+e['id'])
        if e.get('certainty') in ('inferred','indirect','unknown') and rel!='proposed' and not e.get('label'):
            issues.append('show evidence limits at '+e['id'])
    if s.get('node_table'):return
    for n in s['nodes']:
        if n.get('amount') is not None:
            for k in ('unit','data_ref'):
                if not n.get(k):issues.append(n['id']+' missing '+k)
            n['label']+='\n'+str(n['amount'])+' '+str(n.get('unit',''))

def check(s,issues):
    ids={n['id']:n for n in s['nodes']}
    groups={p['id']:p for p in s.get('groups',[])}
    req=s.get('must_include',{})
    evidence={c['id']:c for c in s.get('citations',[])}
    synonyms=defaultdict(list);incoming=defaultdict(list);outgoing=defaultdict(list)
    states=defaultdict(list);signed={};links={}
    for key,n in ids.items():
        for attr in ('entity_type','canonical','ref'):
            if not n.get(attr):issues.append(key+' missing '+attr)
        for alias in [n.get('canonical','')]+n.get('aliases',[]):synonyms[alias].append(key)
        unit=(n.get('species'),n.get('canonical'),n.get('entity_type'),n.get('state'),n.get('compartment'),n.get('condition'))
        states[unit].append(key)
        if groups:
            zone=groups.get(n.get('compartment'))
            if not zone or key not in zone['members']:issues.append('wrong compartment '+key)
            if n.get('spans_boundary') and (not zone or 'axis_x' not in zone):issues.append('missing boundary '+key)
        if n.get('entity_type') in ('complex','family') and not n.get('members') and not n.get('members_unknown'):
            issues.append('specify members or uncertainty '+key)
        for field,expected in req.get('entities',{}).get(key,{}).items():
            if n.get(field)!=expected:issues.append('source identity '+key+' '+field)
        if n.get('amount') is not None:
            r=evidence.get(n.get('data_ref'),{})
            token=str(n['amount'])+' '+str(n.get('unit',''))
            if not re.search(r'(?<![\d.])'+re.escape(token)+r'(?!\w)',r.get('quote','')):issues.append('unverified value '+key)
    if set(req.get('entities',{}))-ids.keys():issues.append('omitted required entity')
    for unit,dup in states.items():
        if len(dup)>1 and not all(ids[k].get('repeat_reason') for k in dup):issues.append('ambiguous duplicate '+str(dup))
    for alias,keys in synonyms.items():
        if len({ids[k].get('entity_type') for k in keys})>1:
            labels=[ids[k]['label'] for k in keys]
            if len(set(labels))<len(labels):issues.append('ambiguous visible names '+alias)
    for e in s['edges']:
        a,b=e['src'],e['dst'];k=e['id'];rel=e['relation']
        if a not in ids or b not in ids:issues.append('unknown endpoint '+k);continue
        if rel=='transport':
            if ids[a]['canonical']!=ids[b]['canonical'] and not e.get('identity_basis'):issues.append('verify transported identity '+k)
            if ids[a].get('compartment')==ids[b].get('compartment') and not e.get('location_basis'):issues.append('missing origin and destination '+k)
        if rel not in ('binding','association'):
            incoming[b].append(k);outgoing[a].append(k)
        pair=(a,b,e.get('condition',''))
        if rel in ('activation','inhibition'):
            if pair in signed and signed[pair]!=rel:issues.append('contradictory sign under same conditions '+k)
            signed[pair]=rel
        links[k]={'source':a,'target':b,'meaning':rel,'glyph':e['kind'],'ref':e['ref'],'condition':e.get('condition'),'basis':e.get('basis')}
    for key,expected in req.get('branches',{}).items():
        if set(outgoing[key])!=set(expected):issues.append('outgoing branch mismatch '+key)
    for sequence in req.get('feedback',[]):
        path=[links.get(k,{}) for k in sequence]
        if not path or any(not e or e['meaning'] in ('binding','association') or e['target']!=f.get('source') for e,f in zip(path,path[1:]+path[:1])):
            issues.append('missing directed feedback '+str(sequence))
    for k in req.get('exclude',[]):
        if k in ids or k in links:issues.append('excluded item drawn '+k)
    return dict(entities=ids,edges=links,alias_index=dict(synonyms),directed_in=dict(incoming),directed_out=dict(outgoing),
                glyphs=s.get('legend',{}),limitations=s.get('uncertainty',[]))

def visual(idx,s,boxes,issues):
    for n in s['nodes']:
        k=n['id'];node=idx['node-'+k]
        for key,field in [('data-type','entity_type'),('data-state','state'),('data-compartment','compartment')]:
            if node.get(key)!=n.get(field,''):issues.append('identity readback '+k+' '+field)
        if n.get('source_cell'):
            c=n['source_cell']
            visible=[''.join(t.itertext()).strip() for t in node.iter() if t.get('id','').startswith('label-'+k+'-')]
            if not visible or (c['value'] and c['value']+' '+c['unit'] not in visible):
                issues.append('final value differs from source cell '+k)
            if c['category']:
                swatch=idx['swatch-'+c['category']]
                if swatch.get('fill')!=idx['box-'+k].get('fill') or swatch.get('fill')!=s['classes'][c['category']]['fill']:
                    issues.append('table category and legend mismatch '+k)
        if n.get('compartment'):
            group=idx['group-'+n['compartment']]
            if group not in node.iterancestors():issues.append('outside assigned group '+k)
            panel=group.find('{*}rect')
            x,y,w,h=[float(panel.get(attr)) for attr in ('x','y','width','height')]
            a,b,c,d=boxes[k]
            if not (x<=a and y<=b and a+c<=x+w and b+d<=y+h):issues.append('outside assigned region '+k)
            if n.get('spans_boundary'):
                for j in (0,1):
                    edge=idx['boundary-'+n['compartment']+'-'+str(j)]
                    t=float(edge.get('x1'))
                    if not (a<t<a+c and float(edge.get('y1'))<b and b+d<float(edge.get('y2'))):issues.append('misplaced membrane object '+k)
    for e in s['edges']:
        key=e['id'];g=idx['edge-'+key]
        legend=idx['legend-'+e['kind']]
        def profile(group):
            return [(el.tag.split('}')[-1],el.get('fill'),el.get('stroke'),el.get('stroke-width'),el.get('stroke-dasharray'))
                    for el in group if not el.tag.endswith('text')]
        if profile(g)!=profile(legend):issues.append('different symbol from legend '+key)
        if g.get('data-kind')!=GLYPH[e['relation']]:issues.append('visible regulation mismatch '+key)
