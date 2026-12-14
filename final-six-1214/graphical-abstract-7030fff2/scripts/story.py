"""One-page editable abstract with literal support and a proportional quantitative panel."""
import argparse,json,hashlib,math,re,sys
from pathlib import Path
from html import escape
import drawkit
from xml.etree import ElementTree as ET

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def norm(s):return ' '.join(str(s).split())
def xml(s):return escape(str(s),quote=True)
roles=('question','method','result','conclusion')
def reference(src,r):
    path=(src/r['file']).resolve()
    if src.resolve() not in path.parents or not path.is_file():raise ValueError('Choose an actual input file')
    if path.suffix.lower()=='.pdf':
        import fitz
        with fitz.open(path) as doc:
            page=r.get('page')
            if type(page)!=int or not 1<=page<=len(doc):raise ValueError('Provide a physical PDF page')
            full=doc[page-1].get_text()
    else:full=path.read_text(encoding='utf-8-sig')
    quote=norm(r['quote'])
    if not quote or quote not in norm(full) or not norm(r['locator']):raise ValueError('No matching source passage at '+str(r.get('locator')))
    return dict(file=r['file'],locator=r['locator'],page=r.get('page'),quote=quote,sha256=digest(path))

def support(src,s):
    refs={k:reference(src,r) for k,r in s['references'].items()}
    for k in roles:
        row=s[k]
        if not norm(row['text']) or row.get('ref') not in refs:raise ValueError('Missing claim or reference for '+k)
    if not norm(s.get('boundary','')):raise ValueError('Name the limitation on the conclusion')
    points=s.get('points',[])
    if points:
        unit=norm(s['unit'])
        if not unit or len(points)>4:raise ValueError('Use 1–4 matched points and a common unit')
        for row in points:
            token=str(row['value'])
            v=float(token)
            quote=refs[row['ref']]['quote']
            if not math.isfinite(v) or not re.search(r'(?<![\d.+−-])'+re.escape(token)+r'(?![\d.]\d|\d)',quote) or unit not in quote:
                raise ValueError('Value or unit not in the same excerpt: '+token+' '+unit)
            if not norm(row['label']):raise ValueError('Label the quantity')
    return refs

def render(s,refs):
    L=['<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="760" viewBox="0 0 1440 760" font-family="Arial, Helvetica, sans-serif">',
       '<title>'+xml(s['title'])+'</title>','<metadata>'+xml(json.dumps(refs,ensure_ascii=False))+'</metadata>']
    add=L.append
    ink='#142F41';teal='#006D69';mid='#435E6B'
    def panel(x,y,w,h,c,rad=0):add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rad}" fill="{c}"/>')
    def text(id,x,y,content,size,width,limit,color=ink,bold=False):
        lines=drawkit.wrap_text(str(content),size,width*.92)
        if len(lines)>limit or any(drawkit.est_width(i,size)>width for i in lines):
            raise ValueError('Shorten '+id+' or use the free graph layout; text would be cut')
        add(f'<text id="{xml(id)}" x="{x}" y="{y}" fill="{color}" font-weight="{700 if bold else 400}" font-size="{size}">')
        for j,line in enumerate(lines):add(f'<tspan x="{x}" y="{y+j*round(size*1.28)}">{xml(line)}</tspan>')
        add('</text>')
    panel(0,0,1440,760,'white')
    panel(52,37,50,7,teal)
    text('headline',52,99,s['title'],39,1330,1,ink,True)
    panel(52,127,1336,2,'#C8D9DC')
    panel(488,159,492,420,'#E6F5F1',18)
    positions=[(52,190,397,4),(52,399,397,5),(522,202,425,3),(1019,190,370,5)]
    for i,(name,(x,y,w,n)) in enumerate(zip(roles,positions)):
        row=s[name];ref=row['ref']
        add(f'<g id="node-{name}" data-evidence="{xml(ref)}">')
        text(name+'-tag',x,y,f'{i+1:02}   '+row.get('heading',name.upper())+'   ['+ref+']',17,w,1,teal,True)
        text('text-'+name,x,y+48,row['text'],27 if name=='result' else 23,w,n,ink,True if name in ('result','question') else False)
        add('</g>')
    panel(52,348,382,1,'#C3D7DA')
    text('scope-title',1019,430,s.get('boundary_label','LIMIT'),17,360,1,'#93491C',True)
    text('scope',1019,467,s['boundary'],20,365,5,mid)
    points=s.get('points',[])
    if points:
        vals=[float(i['value']) for i in points]
        lo,hi=min(vals+[0]),max(vals+[0])
        if hi==lo:hi=1
        def axis(v):return round(658+192*(v-lo)/(hi-lo),3)
        baseline=axis(0)
        add(f'<g id="evidence-bars" data-min="{lo}" data-max="{hi}" data-zero="{baseline}">')
        for i,(o,v) in enumerate(zip(points,vals)):
            y=359+i*43
            add(f'<g id="mark-{i}" data-source="{xml(o["ref"])}" data-value="{xml(o["value"])}" data-unit="{xml(s["unit"])}">')
            text('label-'+str(i),522,y+16,o['label'],16,127,1)
            end=axis(v)
            panel(min(end,baseline),y,round(abs(end-baseline),3),20,teal if i%2 else '#45668B',1)
            text('value-'+str(i),862,y+16,o['value'],17,90,1,ink,True)
            add('</g>')
        add(f'<path d="M {baseline} 354 V {385+(len(vals)-1)*43}" stroke="#284A5C" stroke-width="1.5"/>')
        text('metric',522,552,s['metric']+' ('+s['unit']+')',16,424,1,mid,True)
        add('</g>')
    else:
        text('evidence-detail',522,380,s['detail'],23,425,6,teal)
    panel(52,610,1336,2,'#C8D9DC')
    if len(refs)>6:raise ValueError('Compress or split the source key to keep it readable')
    for i,(key,row) in enumerate(refs.items()):
        loc=(('p. '+str(row['page'])+' · ') if row.get('page') else '')+row['locator']
        text('ref-'+str(i),52+(i%2)*672,650+(i//2)*35,'['+key+']  '+loc,16,650,1,mid)
    add('</svg>')
    svg='\n'.join(L)
    root=ET.fromstring(svg)
    if len({x.get('id') for x in root.iter() if 'id' in x.attrib})!=sum('id' in x.attrib for x in root.iter()):raise ValueError('duplicate IDs')
    return svg

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('spec',type=Path);ap.add_argument('--input',type=Path,default=Path('/input'));ap.add_argument('--output',type=Path,default=Path('/app/output'))
    args=ap.parse_args();src=args.input;out=args.output
    if src.resolve()==out.resolve() or src.resolve() in out.resolve().parents:raise ValueError('Output must be separate from input')
    out.mkdir(parents=True,exist_ok=True)
    case=load(src/'case.json');s=load(args.spec)
    result=dict(case_id=case.get('case_id',case.get('id')),status='partial',exceptions=[],artifacts={},sources=[],change_record=[])
    try:
        refs=support(src,s)
        svg=render(s,refs)
        paths={}
        for ext,normal in [('svg','diagram.svg'),('png','preview.png'),('pdf','preview.pdf')]:
            name=s.get('names',{}).get(ext,normal)
            if Path(name).name!=name or Path(name).suffix.lower()!='.'+ext:raise ValueError('Use plain artifact names')
            paths[ext]=str(out/name)
        Path(paths['svg']).write_text(svg,encoding='utf8')
        exports=drawkit.export_svg(paths['svg'],paths['png'],paths['pdf'],dpi=156)
        result.update(editable_source=paths['svg'],export_svg=paths['svg'],sources=refs,uncertainty=s.get('uncertainty',[s['boundary']]),
            content_map={**{k:dict(s[k],element='text-'+k) for k in roles},'points':s.get('points',[])},
            summary=s['result']['text'],change_record=[dict(action='build',spec_sha256=digest(args.spec),source=digest(Path(paths['svg'])))])
        result['artifacts']={'editable_source':paths['svg']}
        for ext in ['png','pdf']:
            if exports.get(ext) and Path(paths[ext]).stat().st_size>0:result['artifacts']['export_'+ext]=result['export_'+ext]=paths[ext]
            else:result['exceptions'].append('Missing '+ext)
        result['export_artifact']={k:v for k,v in result['artifacts'].items() if k.startswith('export_')}
        result['compliance_checks']=dict(anchors=list(refs),artifact_sha256={k:digest(Path(v)) for k,v in result['artifacts'].items()},notes=exports.get('notes',[]))
        result['status']='ok' if result['case_id'] and not result['exceptions'] else 'partial'
    except (ValueError,KeyError,TypeError,OSError,IndexError) as exc:result['exceptions'].append(str(exc))
    c=case.get('output_contract') or {}
    if isinstance(c,dict) and isinstance(c.get('properties'),dict):c=c['properties']
    for k in c:
        if not isinstance(k,str) or k in result:continue
        result[k]=s.get('contract_values',{}).get(k)
        if result[k] is None:result['status']='partial';result['exceptions'].append('Review field '+k)
    (out/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print(result['status'],result['exceptions'])
    return int(result['status']!='ok')
if __name__=='__main__':sys.exit(main())
