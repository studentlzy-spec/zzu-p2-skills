"""Compile a sourced plan or minimally edit an existing SVG, reopen all deliverables."""
from pathlib import Path
from decimal import Decimal
import argparse,sys,json,hashlib,time,shutil,re,copy
import fitz
from PIL import Image
import bindings,deliver,finish,values,compose

def read(p):
    return Path(p).read_text(encoding='utf-8-sig')
def load(p):return json.loads(read(p))
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def compact(x):return ''.join(str(x).replace('\u00ad','').split())
def local(base,name):
    p=(base/name).resolve()
    if base.resolve() not in p.parents or not p.is_file():raise ValueError('supply a file under the source root: '+name)
    return p

def sources(spec,root,errors):
    catalog={}
    for ref in spec.get('citations',[]):
        key=ref['id']
        if not key or key in catalog:raise ValueError('duplicate or empty citation id')
        entry=catalog[key]=dict(ref)
        try:
            p=local(root,ref['file'])
            entry['sha256']=sha(p)
            if ref.get('sha256') and ref['sha256']!=entry['sha256']:raise ValueError('source bytes changed')
            if not ref.get('locator'):raise ValueError('supply a page, figure, row or record locator')
            quote=compact(ref.get('quote',''))
            if p.suffix.lower()=='.pdf':
                with fitz.open(p) as doc:
                    n=ref['page']
                    if type(n)!=int or not 1<=n<=len(doc):raise ValueError('physical page out of bounds')
                    text=doc[n-1].get_text()
            elif quote:
                lines=read(p).splitlines()
                a=ref.get('start',1);b=ref.get('end',len(lines))
                if not 1<=a<=b<=len(lines):raise ValueError('check line interval')
                text='\n'.join(lines[a-1:b])
            if quote and quote not in compact(text):raise ValueError('quote not located')
            if not quote and not ref.get('observation'):raise ValueError('supply a short quote or an actual visual observation')
            entry['check']='located' if quote else 'observation; inspect manually'
        except Exception as ex:
            errors.append(key+': '+str(ex));entry['check']='unresolved'
    for r in spec.get('relations',[]):
        item=catalog.get(r['ref'],{})
        if not item.get('observation') and not r.get('basis'):
            for role in ('from','to'):
                if compact(r[role]) not in compact(item.get('quote','')):
                    errors.append('verify relation endpoint '+r[role]+' or document aliases and interpretation in basis')
    rows=spec.get('series',[])
    tabular=[r for r in rows if r.get('source')]
    cells=values.verify_series(tabular,root)
    errors.extend(cells['issues'])
    for row in rows:
        if row.get('source'):continue
        ref=catalog.get(row['ref'],{})
        quote=ref.get('quote','')
        number=str(row['value'])
        if not ref.get('observation') and (not re.search(r'(?<![\d.,+\-−])'+re.escape(number)+r'(?!\d|[.,]\d)',quote) or row['unit'] not in quote):
            errors.append(row['id']+': verify printed number and unit or bind a source table')
    if tabular:
        for row,rec in zip(tabular,cells['bindings']):
            rec['ref']=row['ref']
            if row['ref'] in catalog:errors.append('duplicate source ref '+row['ref'])
            catalog[row['ref']]=rec
    if not catalog:errors.append('missing primary sources')
    return catalog,cells

def actual(svg,pdf,png,expected,errors):
    from xml.etree import ElementTree as ET
    tree=ET.parse(svg)
    txt=[e for e in tree.iter() if e.tag.split('}')[-1]=='text']
    ids={e.get('id'):e for e in tree.iter() if e.get('id')}
    if not txt:errors.append('SVG has no editable text')
    scale=expected.get('scale',{})
    diff=[]
    for row in scale.get('items',[]):
        k=row['id'];bar=ids[k]
        v=Decimal(row['value'])
        w=Decimal(bar.get('width'))
        observed=w*Decimal(scale['maximum'])/Decimal(scale['span'])
        d=abs(observed-v)
        if d>Decimal('0.000001')*Decimal(scale['maximum']) or bar.get('transform'):
            errors.append(k+': bar geometry does not encode the value')
        diff.append(dict(id=k,encoded=str(observed),expected=str(v),delta=str(d)))
    with fitz.open(pdf) as doc:
        if len(doc)!=1:errors.append('expected one sheet')
        page=doc[0]
        page_text=compact(page.get_text())
        unreadable=[e.get('id') for e in txt if compact(''.join(e.itertext())) not in page_text]
        if unreadable:errors.append('check PDF text or symbols '+str(unreadable[:8]))
        if '\ufffd' in page_text:errors.append('replacement characters in PDF')
        fonts=[dict(name=f[3],embedded=bool(doc.extract_font(f[0])[-1])) for f in page.get_fonts() if f[0]]
        preview=page.get_pixmap(matrix=fitz.Matrix(320/page.rect.width,320/page.rect.width))
        if preview.is_unicolor:errors.append('blank PDF')
        preview.save(pdf.with_name('thumbnail.png'))
        spans=[sp for block in page.get_text('dict')['blocks'] for ln in block.get('lines',[]) for sp in ln['spans'] if sp['text'].strip()]
        for sp in spans:
            x,y,X,Y=sp['bbox']
            if x< -1 or y< -1 or X>page.rect.width+1 or Y>page.rect.height+1:
                errors.append('text outside PDF '+sp['text'][:24])
        pt=min((x['size'] for x in spans),default=None)
        size=list(page.rect)[2:]
    with Image.open(png) as im:
        im.load()
        pixels=list(im.size);mode=im.mode;dpi=im.info.get('dpi')
        if all(lo==hi for lo,hi in im.convert('RGB').getextrema()):errors.append('uniform PNG')
    return dict(text_elements=len(txt),missing_in_pdf=unreadable,fonts=fonts,min_points=pt,page_size_pt=size,png_size=pixels,
                mode=mode,dpi=dpi,bar_readback=diff,scope='Displayed glyphs and scientific interpretation need visual review.')

def build(a):
    started=time.monotonic()
    out,work=a.out.resolve(),a.work.resolve()
    out.mkdir(exist_ok=True,parents=True);work.mkdir(exist_ok=True,parents=True)
    case=load(a.case);s=load(a.plan)
    root=a.root.resolve() if a.root else a.case.resolve().parent
    errors=[];catalog,cells=sources(s,root,errors)
    stem=s.get('stem','figure')
    if not re.fullmatch(r'[\w.-]+',stem) or stem in ('before','thumbnail','result','.','..'):raise ValueError('choose a plain output stem')
    svg,pdf,png=[out/(stem+'.'+ext) for ext in ('svg','pdf','png')]
    style=bool(s.get('source_svg'))
    src=local(root,s['source_svg']) if style else work/'draft.svg'
    if style and src.parent==out:raise ValueError('keep the source outside the output directory')
    actions=s.get('edits',[])
    if style:
        expected=dict(bindings=s['bindings'],scale=s.get('scale',{}),relations=s.get('relations',[]))
        if not s.get('change_reason'):errors.append('document edits or why the source is unchanged')
        known={r.get('id') for r in expected['bindings']}
        for op in actions:
            if op.get('id') not in known:errors.append('bind edit '+str(op.get('id'))+' to a source and final expectations')
    else:
        expected=compose.layout(s,src,errors)
    for key in ('question','method','result','claim','boundary'):
        if not s.get('refs',{}).get(key) or s['refs'][key] not in catalog:errors.append(key+': unlocated source')
    for row in expected['bindings']:
        if row.get('ref') not in catalog:errors.append('unknown source for '+row['id'])
    ledger=work/'ledger.json'; editfile=work/'changes.json'
    save(ledger,expected['bindings'])
    if actions:save(editfile,actions)
    digest=sha(src)
    keyfile=out/(stem+'.audit.json')
    if not style and actions:
        errors.append('Use source_svg and final bindings for edits to a frozen file')
    if a.verify:
        old=load(out/'revision.json')
        if old.get('case_sha256')!=sha(a.case):errors.append('case version changed')
        if old['plan_sha256']!=sha(a.plan) or old['input_sha256']!=digest:errors.append('plan or input changed; rebuild')
        if old['sources']!=catalog:errors.append('source version changed; rebuild')
        for k,h in old['exports'].items():
            if sha(out/k)!=h:errors.append('changed export '+k)
    else:
        argv=[str(src),str(out),'--stem',stem,'--dpi',str(s.get('dpi',300))]
        if actions:argv+=['--edits',str(editfile)]
        if deliver.main(argv)==2:raise ValueError('see export error; use a new folder for each build')
    audit=load(keyfile)
    errors.extend(audit['issues'])
    if digest!=sha(src) or sha(svg)!=audit['sha256']['output']:errors.append('SVG version mismatch')
    before=None
    if style or actions or s.get('before'):
        previous=local(root,s['before']) if s.get('before') and not style else src
        before=out/'before.svg'
        if previous.resolve()==before.resolve():raise ValueError('protect the original')
        if not a.verify:shutil.copyfile(previous,before)
        if sha(before)!=sha(previous):errors.append('original was changed')
    binding=out/'bindings.json'
    bindings.check(svg,ledger,binding,before,editfile if actions else None)
    checked=load(binding)
    errors.extend(checked['issues'])
    if actions and not checked['changes']:errors.append('edit did not change the source')
    if style and not actions and checked['changes']:errors.append('unrequested change to original')
    if actions and not s.get('change_reason'):errors.append('supply a change reason')
    check=actual(svg,pdf,png,expected,errors)
    if s.get('min_pt') and (check.get('min_points') or 0)<float(s['min_pt'])-.05:errors.append('text below requested print size')
    if s.get('embed_fonts') and (not check['fonts'] or any(not x['embedded'] for x in check['fonts'])):errors.append('font embedding unconfirmed')
    review=load(a.review) if a.review else {}
    if review:
        if review.get('svg_sha256')!=sha(svg):errors.append('review version mismatch')
        if not review.get('observations'):errors.append('record actual visual observations')
        errors.extend(review.get('unresolved',[]))
    direction_check=None
    if s.get('relations') or s.get('relation_ledger'):
        import direction
        try:
            ledger_path=local(root,s['relation_ledger']) if s.get('relation_ledger') else local(a.plan.resolve().parent,'relation-ledger.json')
            gold=load(ledger_path)
            direction_check=direction.audit(svg,gold,catalog)
            direction_check.update(reference_sha256=sha(ledger_path),reference_rows=gold)
            if len(gold)!=len(s.get('relations',gold)):direction_check['issues'].append('Relation count differs from the independent transcription')
            if a.verify and old.get('ledger_sha256')!=sha(ledger_path):direction_check['issues'].append('Relation ledger changed since export')
        except Exception as ex:direction_check=dict(issues=['Supply and verify independent relation-ledger.json: '+str(ex)])
        direction_check['status']='partial' if direction_check['issues'] else 'ok'
        errors.extend(direction_check['issues'])
        save(out/'direction-audit.json',direction_check)
    links={'direction_check':direction_check,'refs':s['refs'],'source_index':catalog,'table':cells,'by_reference':checked['by_reference'],
           'objects':expected['bindings'],'scale':expected.get('scale'),'relations':expected.get('relations'),
           'decisions':s.get('decisions',[]),'omissions':s.get('omissions',[])}
    save(out/'source-map.json',links)
    changes=dict(case_sha256=sha(a.case),action='source_edit' if style else 'build',plan_sha256=sha(a.plan),input_sha256=digest,
        exports={f.name:sha(f) for f in (svg,pdf,png)},sources=catalog,reason=s.get('change_reason'),
        changes=checked['changes'],edits=actions,before_sha256=sha(before) if before else None)
    if not style and not actions:
        # Probe only a disposable copy and confirm an actual round trip in the source, never alter the deliverable.
        copy_tree=deliver.parse(svg.read_bytes())
        original=copy_tree.xpath("//*[@id='question']")[0].text
        marker=original+' [edit]'
        deliver.prepare_edits(copy_tree.getroot(),[dict(id='question',text=marker)])
        changed=copy_tree.xpath("//*[@id='question']")[0].text==marker
        deliver.prepare_edits(copy_tree.getroot(),[dict(id='question',text=original)])
        reverted=copy_tree.xpath("//*[@id='question']")[0].text==original
        changes['edit_probe']=dict(on_copy=True,id='question',changed=changed,restored=reverted)
        if not (changed and reverted):errors.append('edit probe failed')
    if direction_check:changes['ledger_sha256']=direction_check.get('reference_sha256')
    if not a.verify:save(out/'revision.json',changes)
    save(out/'figure-plan.json',s)
    files=dict(svg=svg.name,pdf=pdf.name,png=png.name,proof=keyfile.name,bindings=binding.name,source_map='source-map.json',
               revision_log='revision.json',thumbnail='thumbnail.png',plan='figure-plan.json')
    if direction_check:files['direction_record']='direction-audit.json'
    if before:files['before_svg']=before.name
    checks=dict(export=audit,actual=check,bindings_status=checked['status'],svg_sha256=sha(svg),
                elapsed_seconds=round(time.monotonic()-started,3))
    fields=dict(editable_source=svg.name,export_svg=svg.name,export_artifact=dict(png=png.name,pdf=pdf.name),
                content_map=links,compliance_checks=checks,exceptions=list(dict.fromkeys(errors)),export_png=png.name,export_pdf=pdf.name)
    for k,v in s.get('contract_values',{}).items():
        if k not in fields:fields[k]=v
        elif fields[k]!=v:errors.append('measured data cannot be overwritten: '+k)
    report=dict(kind='drawing',fields=fields,files=files,summary=s['claim'],sources=catalog,evidence=links,
        change_record=[changes],issues=list(dict.fromkeys(errors)),uncertainty=s.get('uncertainty',[]),
        visual_review=review or {'scope':'Machine checks only. Review PDF, PNG and thumbnail.'})
    save(work/'report.json',report)
    return finish.finish(a.case,work/'report.json',out)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('plan',type=Path)
    p.add_argument('--case',type=Path,default=Path('/input/case.json'))
    p.add_argument('--work',type=Path,default=Path('/app/work'))
    p.add_argument('--out',type=Path,default=Path('/app/output'))
    for k in ('root','review'):p.add_argument('--'+k,type=Path)
    p.add_argument('--verify',action='store_true')
    a=p.parse_args()
    try:return build(a)
    except Exception as exc:
        case=load(a.case) if a.case.is_file() else {}
        fields=case.get('output_contract',[])
        if isinstance(fields,dict):fields=fields.get('properties',fields)
        report={k:None for k in fields if isinstance(k,str)}
        report.update(case_id=case.get('case_id'),status='partial',exceptions=[str(exc)],
                      uncertainty=['Inspect the retained files and input contract'],change_record=['Stopped before final verification'])
        a.out.mkdir(parents=True,exist_ok=True)
        save(a.out/('failure.json' if (a.out/'result.json').exists() and not a.verify else 'result.json'),report)
        print('partial',str(exc),file=sys.stderr);return 1
if __name__=='__main__':sys.exit(main())
