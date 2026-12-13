"""Interpret only declared relationships. Do not promote evidence strength."""
def check(s,issues):
    roles={}
    containment={m:p['id'] for p in s.get('groups',[]) for m in p['members']}
    signed={}
    for e in s['edges']:
        k=e['id']
        if not e.get('basis'):issues.append('record direction and evidence basis for '+k)
        if e.get('certainty') in ('proposed','uncertain') and not e.get('label') and e['kind']!='dashed':
            issues.append('show uncertainty visibly '+k)
        if e.get('relation') in ('association','binding') and e.get('causal'):
            issues.append('association alone cannot justify a causal arrow '+k)
        pair=e['src'],e['dst'],e.get('condition','')
        if e['kind'] in ('arrow','stop'):
            if pair in signed and signed[pair]!=e['kind']:issues.append('opposite signs under the same condition '+k)
            signed[pair]=e['kind']
        roles[k]=dict(endpoints=[e['src'],e['dst']],meaning=e.get('relation'),basis=e.get('basis'),
                      condition=e.get('condition'),certainty=e.get('certainty'),evidence=e['ref'])
    for child,parent in s.get('must_include',{}).get('inside',{}).items():
        if containment.get(child)!=parent:issues.append('containment mismatch '+child)
    return dict(relationships=roles,contained_in=containment,
                note='Endpoint, sign and coverage checks support, but cannot replace, interpretation of the primary material.')
