"""Verify plain vertical SVG bars against a frozen CSV and independent axis calibration."""
import csv,re,math,hashlib
from pathlib import Path
from lxml import etree as ET

def scalar(x):
    v=float(x)
    if not math.isfinite(v):raise ValueError('non-finite coordinate or value')
    return v

def ymap(el,y):
    for e in [el,*el.iterancestors()]:
        if any(e.get(key) is not None for key in ('clip-path','mask','filter','opacity','display','visibility','style','class')):
            raise ValueError('review styling, visibility or clipping manually')
        t=e.get('transform','').strip()
        if not t:continue
        pattern=r'(translate|scale|matrix)\s*\(([^()]*)\)'
        if re.sub(pattern,'',t).strip(' ,\t\r\n'):raise ValueError('unsupported transform')
        for kind,args in reversed(re.findall(pattern,t)):
            v=[scalar(a) for a in re.split(r'[,\s]+',args.strip())]
            if kind=='translate' and len(v) in (1,2):y+=v[1] if len(v)==2 else 0
            elif kind=='scale' and len(v) in (1,2) and min(v)>0:y*=v[-1]
            elif kind=='matrix' and len(v)==6 and v[1]==v[2]==0 and min(v[0],v[3])>0:y=v[3]*y+v[5]
            else:raise ValueError('review transform orientation and scale')
    return scalar(y)

def bar(el,row,base):
    if ET.QName(el).localname!='rect':raise ValueError('expected a native rectangle')
    if any(ET.QName(q).localname in ('style','use') for q in el.getroottree().getroot().iter() if isinstance(q.tag,str)):
        raise ValueError('review CSS and references before inferring geometry')
    cfg=row['bar']
    src=Path(cfg['csv'])
    if src.is_absolute() or '..' in src.parts:raise ValueError('place frozen CSV beside the ledger')
    src=(base/src).resolve()
    if base.resolve() not in src.parents:raise ValueError('outside the ledger directory')
    digest=hashlib.sha256(src.read_bytes()).hexdigest()
    if cfg.get('sha256') and digest!=cfg['sha256']:raise ValueError('table version changed')
    with src.open(encoding='utf-8-sig',newline='') as f:
        data=csv.DictReader(f)
        if not data.fieldnames or len(set(data.fieldnames))!=len(data.fieldnames):raise ValueError('ambiguous table headers')
        rows=list(data)
    n=cfg['row']
    if type(n)!=int or not 1<=n<=len(rows):raise ValueError('invalid CSV data row')
    datum=rows[n-1]
    if datum[cfg['group_column']]!=cfg['group'] or datum[cfg['unit_column']]!=cfg['unit']:raise ValueError('row group or unit mismatch')
    number=scalar(datum[cfg['field']])
    baseline=scalar(cfg['zero_y'])
    units=scalar(cfg['tick_value'])
    step=(scalar(cfg['tick_y'])-baseline)/units
    if step>=0 or scalar(el.get('height'))<0 or scalar(el.get('width'))<=0:raise ValueError('check y axis or rectangle')
    top=scalar(el.get('y',0))
    actual=[ymap(el,top),ymap(el,top+scalar(el.get('height')))]
    target=sorted([baseline,baseline+number*step])
    if max(abs(a-b) for a,b in zip(actual,target))>.5:raise ValueError(f'bar y bounds {actual} vs CSV expected {target}')
    return dict(sha256=digest,data_row=n,field=cfg['field'],value=number,unit=cfg['unit'],group=cfg['group'],actual_y=actual,expected_y=target)
