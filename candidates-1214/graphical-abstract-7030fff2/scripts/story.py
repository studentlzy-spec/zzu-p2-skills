"""Compare final editable labels to short, located passages in local sources."""
from pathlib import Path
from hashlib import sha256
from xml.etree import ElementTree as ET
import re

def norm(s):
    return ''.join(str(s).split()).replace('−','-')

def has_token(value,text):
    # Neither 5% in 85% nor 1 s in 1 ms establishes a measurement.
    value=norm(value)
    return bool(value and re.search(r'(?<![0-9+\-])(?<!\d[.,])'+re.escape(value)+r'(?![0-9.])',norm(text)))

def inspect(svg,story,folder):
    root=ET.parse(svg).getroot()
    ids={e.get('id'):e for e in root.iter() if e.get('id')}
    issues=[]
    sources={}
    rows=[]
    positions=[]
    base=Path(folder).resolve()
    for role in ('question','method','result','conclusion'):
        p=story[role]
        k=p['node']
        text=ids['text-'+k]
        node=ids['node-'+k]
        visible=' '.join(text.itertext())
        if any(e.get('display')=='none' or e.get('visibility')=='hidden' or e.get('opacity')=='0' for e in (node,text)):
            issues.append(role+': hidden source label')
        if not norm(p.get('label','')) or norm(p['label']) != norm(visible):
            issues.append(role+': wording changed; compare the rendered label with the reviewed claim')
        if node.get('data-evidence')!=p['ref'] or not p['ref']:
            issues.append(role+': source id mismatch')
        src=(base/p['file']).resolve()
        if base not in src.parents:raise ValueError('Evidence must stay under the input directory')
        if src.suffix.lower()=='.pdf':
            import fitz
            with fitz.open(src) as doc:
                n=int(p['page'])
                if not 1<=n<=len(doc):raise ValueError('PDF page out of range')
                lines=doc[n-1].get_text().splitlines()
        else:
            lines=src.read_text(encoding='utf-8-sig').splitlines()
        a,b=p.get('lines',[1,len(lines)])
        if not 1<=a<=b<=len(lines):raise ValueError('Source line range invalid for '+role)
        block=' '.join(lines[a-1:b])
        if not norm(p['quote']) or norm(p['quote']) not in norm(block):
            issues.append(role+': quote not found at locator')
        for v in p.get('values',[]):
            if not has_token(v,p['quote']) or not has_token(v,visible):
                issues.append(role+': check value, sign and unit '+str(v))
        sources[p['file']]=sha256(src.read_bytes()).hexdigest()
        positions.append((float(text.get('x')),float(text.get('y'))))
        rows.append(dict(role=role,visible=visible,**p))
    if len({r['node'] for r in rows})<4:issues.append('Four independently editable panels required in this mode')
    order=story.get('reading','horizontal')
    if order in ('horizontal','vertical'):
        coords=[p[order=='vertical'] for p in positions]
        if any(b<=a for a,b in zip(coords,coords[1:])):issues.append('Recheck panel reading order')
    elif order!='custom':issues.append('Unknown reading direction')
    if not story.get('scope'):issues.append('Describe the boundary on the interpretation')
    if not rows[2].get('values') and not story.get('qualitative_reason'):
        issues.append('Record result values with units, or explain a genuinely qualitative result')
    return dict(issues=issues,rows=rows,source_sha256=sources,scope=story.get('scope'),
                svg_sha256=sha256(Path(svg).read_bytes()).hexdigest(),reading=order,
                review='Verify causal strength and sign visually. Exact quote matches alone cannot establish either.')
