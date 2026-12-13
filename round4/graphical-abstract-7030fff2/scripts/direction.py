"""Check the actual terminal against an independent transcription, even if bindings are wrong."""
import math,re
from lxml import etree as ET

def num(s):
    v=float(s)
    if not math.isfinite(v):raise ValueError('non-finite SVG position')
    return v

def xy(el,x,y):
    for n in [el,*el.iterancestors()]:
        if any(n.get(k) is not None for k in ('style','class','opacity','display','visibility','clip-path','mask','filter','marker-end','marker-start')):
            raise ValueError('inspect CSS, markers, clipping and visibility manually')
        t=n.get('transform','').strip()
        pattern=r'(scale|translate|matrix)\s*\(([^()]*)\)'
        if re.sub(pattern,'',t).strip(' ,\t\r\n'):raise ValueError('unsupported transform')
        for kind,args in reversed(re.findall(pattern,t)):
            values=list(map(num,re.split(r'[\s,]+',args.strip())))
            if kind=='translate' and len(values) in (1,2):
                x+=values[0];y+=values[1] if len(values)==2 else 0
            elif kind=='scale' and len(values) in (1,2) and all(values):
                x*=values[0];y*=values[-1]
            elif kind=='matrix' and len(values)==6 and values[1]==values[2]==0 and values[0]*values[3]:
                x=x*values[0]+values[4];y=y*values[3]+values[5]
            else:raise ValueError('inspect transform')
    return num(x),num(y)

def terminal(path):
    # Compact horizontal native path or its horizontal reflection, with optional triangle or bar.
    d=path.get('d','')
    if re.search(r'[^MLHZ0-9.,+\s-]',d):raise ValueError('unsupported commands')
    a=re.findall(r'[MLHZ]|[-+]?(?:\d+(?:\.\d*)?|\.\d+)',d)
    if len(a)<5 or a[0]!='M' or a[3]!='H' or path.get('stroke') in (None,'none','transparent'):raise ValueError('expected one visible horizontal path')
    x,y,stop=map(num,[a[1],a[2],a[4]])
    p,q=xy(path,x,y),xy(path,stop,y)
    if abs(q[0]-p[0])<5:raise ValueError('degenerate shaft')
    v=a[5:]
    if not v:return p,q,'association',None
    if len(v)==6 and v[0]==v[3]=='M':raise ValueError('disjoint bar')
    if len(v)==6 and v[0]=='M' and v[3]=='L':
        b,c=xy(path,num(v[1]),num(v[2])),xy(path,num(v[4]),num(v[5]))
        if abs(b[0]-c[0])>.5 or not min(b[1],c[1])<p[1]<max(b[1],c[1]):raise ValueError('invalid stop')
        return p,q,'inhibit',b[0]
    if len(v)==10 and v[0]== 'M' and v[3]==v[6]=='L' and v[9]=='Z':
        tip,b,c=[xy(path,num(v[i]),num(v[i+1])) for i in (1,4,7)]
        if abs(b[0]-c[0])>.5 or abs(tip[1]-p[1])>.5 or not min(b[1],c[1])<p[1]<max(b[1],c[1]):raise ValueError('invalid arrowhead')
        if (tip[0]-b[0])*(tip[0]-(p[0]+q[0])/2)<=0:raise ValueError('inward arrowhead')
        return p,q,'directed',tip[0]
    raise ValueError('unsupported or duplicate terminal')

def audit(svg,ledger,catalog):
    root=ET.parse(str(svg),ET.XMLParser(resolve_entities=False,no_network=True))
    ids={};issues=[];checks=[]
    for el in root.iter():
        k=el.get('id')
        if k and k in ids:issues.append('duplicate id '+k)
        if k:ids[k]=el
    if not isinstance(ledger,list) or not ledger:return dict(status='partial',issues=['missing independent relation ledger'],checks=[])
    keys=[r.get('id') for r in ledger]
    if len(set(keys))!=len(keys):issues.append('duplicate ledger row')
    if any(re.fullmatch(r'link-\d+',k) and k not in keys for k in ids):issues.append('unlisted link')
    for row in ledger:
        key=row.get('id','?')
        try:
            ref=catalog[row['ref']]
            if not row.get('basis') or ref.get('check')=='unresolved':raise ValueError('unresolved relationship evidence')
            path=ids[key]
            p,q,kind,x=terminal(path)
            if row['kind']!=kind:raise ValueError('expected '+row['kind']+', rendered '+kind)
            nodes=[]
            for side in ('left','right'):
                el=ids[row.get(side+'_id',key+'-'+side)]
                label=' '.join(''.join(el.itertext()).split())
                pos=xy(el,num(el.get('x')),num(el.get('y')))
                nodes.append((pos,label))
            nodes.sort()
            left,right=nodes
            if not left[0][0]<min(p[0],q[0])<max(p[0],q[0])<right[0][0] or any(abs(z[0][1]-p[1])>32 for z in nodes):
                raise ValueError('line does not connect the indicated row')
            if sorted([row['from'],row['to']])!=sorted([left[1],right[1]]) or left[1]==right[1]:raise ValueError('entity labels differ or ambiguous')
            if kind!='association':
                if min(abs(x-p[0]),abs(x-q[0]))>12:raise ValueError('detached tip')
                target=left[1] if x<(p[0]+q[0])/2 else right[1]
                if target!=row['to']:raise ValueError('terminal points to '+target+' instead of '+row['to'])
            if row.get('label') and ''.join(ids[key+'-verb'].itertext()).strip()!=row['label']:raise ValueError('verb differs')
            checks.append(dict(id=key,measured=kind,left=left,right=right,terminal_x=x,reference=row['ref']))
        except Exception as ex:issues.append(str(key)+' '+str(ex))
    return dict(status='partial' if issues else 'ok',checks=checks,issues=issues)
