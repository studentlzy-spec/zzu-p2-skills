"""Drive the baseline ppt_kit from a case. Bind real rendered pages to the same editable deck."""
from pathlib import Path
import json,hashlib,sys,shutil,subprocess,argparse,tempfile,os,re,math
from pptx import Presentation
import ppt_kit as kit
import focus

def read(p):return json.loads(p.read_text('utf-8-sig'))
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(s):return ''.join(str(s or '').replace('\u00ad','').split())
def lines(v):return '\n'.join(v) if isinstance(v,list) else v or ''
def page_proof(deck,pdf,out,rows,problems):
    import fitz
    with fitz.open(pdf) as doc:
        if not doc.is_pdf or len(doc)!=len(deck.slides):raise ValueError('PDF page count differs from PPTX')
        for i,(pg,row) in enumerate(zip(doc,rows),1):
            if abs(pg.rect.width-deck.slide_width/12700)>1 or abs(pg.rect.height-deck.slide_height/12700)>1:
                problems.append(f'Page {i}: wrong export dimensions')
            text=norm(pg.get_text())
            if '\ufffd' in text:problems.append(f'Page {i}: unreadable PDF glyph')
            for v in row['visible']:
                if norm(v) and norm(v) not in text:problems.append(f'Page {i}: PDF missing text {v[:65]}')
            sizes=[span['size'] for b in pg.get_text('dict',flags=0)['blocks'] for line in b.get('lines',[]) for span in line['spans'] if span['text'].strip()]
            px=pg.get_pixmap(dpi=120,alpha=False)
            if px.is_unicolor:problems.append(f'Page {i}: blank preview')
            png=out/f'page-{i:02d}.png'
            px.save(png)
            row.update(preview=png.name,png_sha256=sha(png),fonts=sorted({font[3] for font in pg.get_fonts()}),smallest_pt=round(min(sizes),1) if sizes else None)
def project(a):
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    case=read(a.case);p=read(a.spec)
    pages=p['pages'];template=a.template.resolve()
    file=out/p.get('deck_name','presentation.pptx')
    if file.parent!=out or file.suffix.lower()!='.pptx' or file.is_symlink():raise ValueError('Use a plain deck_name')
    inputs={k:sha(x) for k,x in [('case',a.case),('plan',a.spec),('template',template)]}
    if a.source:inputs['source']=sha(a.source)
    mode=p.get('mode','new')
    if mode not in ('new','edit'):raise ValueError('Use new or edit. For a full adaptation first map the source and target manually.')
    if (mode=='edit')!=bool(a.original):raise ValueError('Use --original exactly for mode=edit. An original will never be silently discarded.')
    if a.original:inputs['original']=sha(a.original)
    problems=[]
    if not pages:raise ValueError('No slides')
    if p.get('slide_count',len(pages))!=len(pages):problems.append('Plan count differs from requested length')
    if p.get('case_id',case['case_id'])!=case['case_id']:problems.append('Wrong case ID')
    contract=case.get('output_contract',{})
    fields=contract.get('properties',contract) if isinstance(contract,dict) else contract
    if isinstance(fields,list):fields={k if isinstance(k,str) else k.get('name',k.get('key')):{} for k in fields}
    if not isinstance(fields,dict) or None in fields:raise ValueError('Inspect original output_contract')
    draft={k:None for k in fields};draft.update(case_id=case['case_id'],output_contract=contract,status='partial',exceptions=['Build or proof incomplete'])
    if a.action=='build' and file.exists():raise ValueError('Use a fresh output directory')
    for key,count in [('slide_count',len(pages)),('slot_seconds',p.get('slot_seconds')),('audience',p.get('audience'))]:
        if key in case and case[key]!=count:problems.append('Mismatch with original case '+key)
    if case.get('duration_min') and p.get('slot_seconds') and abs(float(case['duration_min'])*60-p['slot_seconds'])>0.5:
        problems.append('Mismatch with case duration')
    save(out/'result.json',draft)
    context=focus.prepare(p,a,problems)
    if a.action=='build':
        if mode=='edit':
            import amend
            log=amend.apply(a.original,template,file,p)
        else:
            if any(x.get('edits') for x in pages):raise ValueError('Explicit edits require mode=edit')
            log=kit.build(str(template),p,str(file),str(a.spec.resolve().parent))
        log.update(inputs=inputs,deck_sha256=sha(file))
        save(out/'build.json',log)
        draft.update(editable_source=file.name,exceptions=['Check the same deck with the verify command'])
        save(out/'result.json',draft)
    else:
        log=read(out/'build.json')
        if inputs!=log['inputs'] or sha(file)!=log['deck_sha256']:raise ValueError('Inputs or editable deck changed. Rebuild in a new directory.')
    if mode=='edit':
        import amend
        if amend.compare(a.original,file,log['original_parts']['changed'])!=log['original_parts']:
            raise ValueError('Protected parts mismatch')
    problems.extend(log['warnings'])
    deck=Presentation(file);tpl=kit.open_template(str(template))
    if len(deck.slides)!=len(pages) or len(log['pages'])!=len(pages):raise ValueError('Plan and actual page count differ')
    if (deck.slide_width,deck.slide_height)!=(tpl.slide_width,tpl.slide_height):problems.append('Page size changed')
    rows=[]
    for i,(slide,page,plan) in enumerate(zip(deck.slides,pages,log['pages']),1):
        source=page.get('evidence',{})
        if not isinstance(source,dict) or not source.get('claim') or not source.get('source') or source.get('page',i)!=i:
            problems.append(f'Page {i}: check claim and locator')
        expected=tpl.slide_masters[plan['master_index']].slide_layouts[plan['layout_index']]
        if slide.slide_layout.part.partname!=expected.part.partname or slide.slide_layout.slide_master.part.partname!=expected.slide_master.part.partname:
            problems.append(f'Page {i}: master/layout differs from template')
        visible=[];bounds=[]
        for obj in slide.shapes:
            if obj.has_text_frame:visible.extend(x.text for x in obj.text_frame.paragraphs if x.text.strip())
            if None not in (obj.left,obj.top,obj.width,obj.height):
                if obj.left < -12700 or obj.top < -12700 or obj.left+obj.width>deck.slide_width+12700 or obj.top+obj.height>deck.slide_height+12700:
                    problems.append(f'Page {i} shape {obj.shape_id}: outside slide')
                bounds.append(dict(id=obj.shape_id,box=[obj.left,obj.top,obj.width,obj.height]))
        if mode=='edit':
            for field in ('title','subtitle','bullets'):
                intended=page.get(field)
                if intended and norm(lines(intended)) not in norm(''.join(visible)):problems.append(f'Page {i}: original text does not match planned {field}')
        for role,idx in plan['slots'].items():
            ph=slide.placeholders[idx]
            if role=='figure':
                path=(a.spec.resolve().parent/page['picture']['path']).resolve()
                if not hasattr(ph,'image') or hashlib.sha256(ph.image.blob).hexdigest()!=sha(path):problems.append(f'Page {i} wrong image')
            elif norm(ph.text)!=norm(lines(page['bullets' if role=='body' else role])):problems.append(f'Page {i}: {role} slot readback')
        notes=slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ''
        if not notes.strip() or norm(notes)!=norm(lines(page.get('notes'))):problems.append(f'Page {i}: notes missing or changed')
        rows.append(dict(page=i,evidence=source,role=page.get('role'),layout=plan['layout'],slots=plan['slots'],visible=visible,notes=notes,bounds=bounds))
    domain=focus.inspect(p,a,deck,rows,context,problems)
    pdf=out/file.with_suffix('.pdf').name
    report=dict(deck_sha256=sha(file),inputs=inputs,pages=rows,checks=domain,renderer=None)
    if a.action=='verify':
        if a.pdf:
            if not a.pdf.is_file():raise ValueError('Missing PDF')
            prior=out/'proof.json'
            if prior.exists():
                record=read(prior)
                if record.get('status')=='ok' and record.get('pdf_sha256')!=sha(a.pdf):raise ValueError('PDF changed since accepted proof')
            if pdf!=a.pdf.resolve():shutil.copyfile(a.pdf,pdf)
            report['renderer']='Operator-supplied PDF. Confirm same-deck export.'
        else:
            lo=shutil.which('libreoffice') or shutil.which('soffice')
            if not lo:raise ValueError('Use --pdf for the actual PowerPoint or LibreOffice export')
            with tempfile.TemporaryDirectory() as tmp:
                subprocess.run([lo,'--headless','-env:UserInstallation='+(Path(tmp)/'profile').as_uri(),'--convert-to','pdf','--outdir',tmp,str(file)],check=True,timeout=90,capture_output=True)
                shutil.copyfile(Path(tmp,pdf.name),pdf)
            report['renderer']='LibreOffice '+Path(lo).name
        page_proof(deck,pdf,out,rows,problems)
        report['pdf_sha256']=sha(pdf)
        review=dict(pptx_sha256=sha(file),pdf_sha256=sha(pdf),pages=[dict(page=r['page'],png_sha256=r['png_sha256'],observation='') for r in rows],unresolved=[])
        save(out/'review-template.json',review)
        if a.review:
            actual=read(a.review)
            if any(actual.get(k)!=review[k] for k in ('pptx_sha256','pdf_sha256')) or len(actual.get('pages',[]))!=len(rows):
                problems.append('Review incomplete or stale')
            for row,obs in zip(review['pages'],actual.get('pages',[])):
                if any(row[k]!=obs.get(k) for k in ['page','png_sha256']) or norm(obs.get('observation')).lower() in ('','ok','pass','通过','todo','无'):
                    problems.append('Verify page '+str(row['page'])+' and record the observed evidence and appearance')
            if not isinstance(actual.get('unresolved'),list):problems.append('Review requires unresolved array')
            else:problems.extend(map(str,actual['unresolved']))
            report['review']=actual
        else:problems.append('Inspect the PNGs, complete a copy of review-template.json and verify with --review and --pdf')
    else:problems.append('Editable draft saved. Run verify with the corresponding PDF.')
    mapped=dict(editable_source=file.name,editable_presentation=file.name,pptx=file.name,presentation=file.name,
        speaker_notes=[r['notes'] for r in rows],page_evidence=rows,content_map=rows,slide_map=rows,evidence_map=rows,
        sources=inputs,uncertainty=p.get('uncertainty',[]),change_record=p.get('changes',['See build.json and proof.json']),
        compliance_checks=domain,evidence=rows,render_record='proof.json',slide_count=len(rows))
    if 'pdf_sha256' in report:
        mapped.update(pdf=pdf.name,export_pdf=pdf.name,export_artifact=pdf.name,previews=[r['preview'] for r in rows],render_checks=report)
    if mode=='edit':
        mapped['change_record']=log['edits']
        mapped['source_comparison']=log['original_parts']
    for k in ('time_budget','questions','outline','mapping','limitations'):
        if k in domain:mapped[k]=domain[k]
    for k,v in p.get('fields',{}).items():
        if k in fields and k not in mapped and k not in ('case_id','output_contract','status','exceptions'):mapped[k]=v
    draft.update(mapped)
    tags={'string':str,'object':dict,'array':list,'integer':int,'number':(float,int),'boolean':bool}
    for k,v in fields.items():
        if k in ('status','exceptions'):continue
        t=v.get('type') if isinstance(v,dict) else v
        if draft.get(k) is None:problems.append('Unresolved contract key '+k)
        elif isinstance(t,str) and t in tags and not isinstance(draft[k],tags[t]):problems.append('Check contract type '+k)
    report.update(status='partial' if problems else 'ok',issues=list(dict.fromkeys(problems)))
    draft.update(status=report['status'],exceptions=report['issues'])
    save(out/'proof.json',report);save(out/'result.json',draft)
    print(draft['status'],draft['exceptions'][:5])
    return 1 if a.action=='verify' and problems or log['warnings'] else 0
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['build','verify'])
    for key in ('spec','template','case','out','pdf','source','original','review'):
        parser.add_argument('--'+key,type=Path,required=key in ('spec','template','case','out'))
    args=parser.parse_args()
    try:rc=project(args)
    except Exception as ex:
        f=args.out/'result.json'
        if f.is_file() and (args.action=='verify' or not (args.out/'build.json').exists()):
            v=read(f);v.update(status='partial',exceptions=[str(ex)]);save(f,v)
        print('Partial:',str(ex),file=sys.stderr);rc=1
    sys.exit(rc)
