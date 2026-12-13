"""One-plan paper -> template deck -> actual render -> per-slide evidence."""
import argparse, hashlib, json, sys, time
from pathlib import Path
import fitz
from pptx import Presentation
import deck, compare, proof, finish, pages, anchors

def save(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def source_pages(paper,work):
    work.mkdir(exist_ok=True,parents=True)
    with fitz.open(paper) as doc:
        if doc.needs_pass: raise ValueError('Protected source, request readable original')
        catalog=[]
        with (work/'paper.txt').open('w',encoding='utf8') as fh:
            for n,page in enumerate(doc,1):
                text=page.get_text('text',sort=True)
                fh.write('\n== Physical page %d ==\n%s\n'%(n,text))
                catalog.append(dict(page=n,bounds=list(page.rect),chars=len(text.strip()),
                    images=[dict(box=i['bbox'],pixels=[i['width'],i['height']]) for i in page.get_image_info()],
                    check_ocr=len(text.strip())<90))
    save(work/'pages-index.json',dict(file=paper.name,sha256=sha(paper),pages=catalog))
    print(len(catalog),'pages. Review images, sparse pages and reading order in the original PDF.')

def resolve(plan,name):
    return (plan.parent/name).resolve()

def prepare(path,p,work):
    p.setdefault('mode','new')
    for key in ('template','source','paper'):
        if p.get(key):p[key]=str(resolve(path,p[key]))
    for n,sp in enumerate(p['slides'],1):
        if sp.get('figure'):sp['figure']=str(resolve(path,sp['figure']))
        refs=[]
        for j,anchor in enumerate(sp.get('anchors',[]),1):
            page=anchor['page']
            ref=f"p. {page} "+str(anchor.get('figure_id') or anchor.get('section') or '')
            refs.append(ref.strip())
            if not anchor.get('clip'):continue
            if sp.get('figure'):raise ValueError(f'Page {n}: choose one main crop; compose multiple panels separately')
            with fitz.open(p['paper']) as doc:
                if type(page)!=int or page<1 or page>len(doc):raise ValueError(f'Page {n} invalid source page')
                pg=doc[page-1]
                rect=fitz.Rect(anchor['clip'])
                if rect.width<3 or rect.height<3 or not pg.rect.contains(rect): raise ValueError(f'Page {n}: use physical PDF points')
                pix=pg.get_pixmap(clip=rect,dpi=200,alpha=False)
                if pix.is_unicolor:raise ValueError(f'Page {n}: blank panel')
                photo=work/f'p{n:02d}-ref{j}.png'
                pix.save(photo)
                sp['figure']=str(photo.resolve())
                anchor['crop_sha256']=sha(photo)
        if refs:sp.setdefault('evidence',refs)
    save(work/'resolved.json',p)
    return work/'resolved.json'

def check(case_path,path,dest,work,external,started):
    original=read(path)
    p=read(work/'resolved.json')
    target=dest/'talk.pptx'
    issues=[]
    state=read(work/'build-state.json')
    if state.get('returncode')!=0 or state.get('output')!=sha(target) or state.get('plan')!=sha(work/'resolved.json'):
        raise ValueError('Build incomplete or mismatched. See deck-audit.json and rebuild before verification.')
    if read(work/'inputs.json')!=versions(path,original):issues.append('Plan or source changed. Rebuild and export again.')
    compare.compare(work/'resolved.json',dest)
    pages.inspect(work/'resolved.json',dest)
    page_map=read(dest/'pages.json')
    build=read(dest/'deck-audit.json')
    comparison=read(dest/'comparison.json')
    issues.extend(comparison['issues']+build['reasons']+page_map['issues'])
    research=anchors.audit(work/'resolved.json',target) if p.get('paper') else {'issues':[],'pages':[]}
    issues.extend(research['issues'])
    if not p.get('audience'):issues.append('Specify the audience')
    if p.get('paper') and len(p['slides'])!=len(page_map['pages']):issues.append('Missing source page map')
    for i,(slide,rec) in enumerate(zip(p['slides'],page_map['pages']),1):
        checks=research['pages'][i-1] if i<=len(research['pages']) else {}
        rec['source_checks']=checks
        rec['anchors']=slide.get('anchors',[])
        if p.get('paper') and not rec['anchors']:issues.append(f'Page {i}: supply a source locator')
        if slide.get('figure'):
            expected=sha(Path(slide['figure']))
            rec['verified_media']=[o['id'] for o in rec['objects'] if o.get('picture_sha256')==expected]
            if not rec['verified_media']:issues.append(f'Page {i}: different picture from source')
            if not slide.get('caption'):issues.append(f'Page {i}: add visible panel identification')
        if slide.get('notes') in [slide.get('title'),' '.join(slide.get('body',[]))]:
            issues.append(f'Page {i}: speaker notes repeat visible text')
        for src in rec['anchors']:
            if not src.get('role') or not src.get('basis'):issues.append(f'Page {i}: explain source role and why the evidence supports this claim')
    page_map['paper_sha256']=sha(Path(p['paper'])) if p.get('paper') else None
    page_map['issues']=list(issues)
    page_map['status']='partial' if issues else 'ok'
    save(dest/'pages.json',page_map)
    proof.render(target,dest,external)
    rendered=read(dest/'render-audit.json')
    issues.extend(rendered['issues'])
    files={'editable_source':'talk.pptx','mapping_file':'pages.json','render_record':'render-audit.json',
           'build_record':'deck-audit.json','template_comparison':'comparison.json'}
    for i,name in enumerate(rendered['files']):
        files['pdf' if name.endswith('.pdf') else 'page_%02d'%(i+1)]=name
    recs=page_map['pages']
    slide_map=[dict(slide=r['page'],claim=r['claim'],role=r['role'],seconds=r['seconds'],limit=r['limit'],
                    anchors=r['anchors'],evidence=r['evidence'],layout=r['layout'],notes=r['notes']) for r in recs]
    fields={'presentation':'talk.pptx','pptx':'talk.pptx','editable_source':'talk.pptx',
        'editable_presentation':'talk.pptx','page_evidence':slide_map,'content_map':slide_map,
        'evidence_map':slide_map,'slide_map':slide_map,'page_map':slide_map,
        'speaker_notes':[s['notes'] for s in slide_map],'slide_count':len(recs),
        'export_artifact':rendered['files'],'render_checks':rendered,'compliance_checks':rendered,
        'render_record':'render-audit.json','version_record':read(work/'inputs.json'),'exceptions':issues,
        'elapsed_build_or_check_seconds':round(time.monotonic()-started,3)}
    import review as page_review
    review=page_review.audit(target,work,rendered,len(recs))
    issues.extend(review['issues'])
    save(dest/'review-audit.json',review)
    files['review_record']='review-audit.json'
    fields['render_checks']=fields['compliance_checks']=dict(rendered,review_status=review['status'])
    fields['exceptions']=list(issues)
    for field,v in p.get('contract_values',{}).items():fields.setdefault(field,v)
    report=dict(kind='slides',summary=p.get('summary') or p.get('goal') or p['slides'][0]['title'],
        issues=list(dict.fromkeys(issues)),files=files,fields=fields,evidence=slide_map,
        sources=read(work/'inputs.json'),change_record=p.get('changes') or ['Built from the recorded plan and layout. See comparison.json for actual objects.'],
        uncertainty=p.get('uncertainty',[]),visual_review=review)
    save(work/'report.json',report)
    return finish.finish(case_path,work/'report.json',dest)

def versions(path,p):
    return {k:dict(name=f.name,sha256=sha(f)) for k,f in [('plan',path)]+
        [(name,resolve(path,p[name])) for name in ('paper','template','source') if p.get(name)]}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('action',choices=['read','build','verify','run'])
    ap.add_argument('path',type=Path)
    ap.add_argument('--case',type=Path,default=Path('/input/case.json'))
    ap.add_argument('--work',type=Path,default=Path('/app/work'))
    ap.add_argument('--out',type=Path,default=Path('/app/output'))
    ap.add_argument('--pdf',type=Path)
    a=ap.parse_args()
    work,dest=a.work.resolve(),a.out.resolve()
    work.mkdir(exist_ok=True,parents=True)
    started=time.monotonic()
    if a.action=='read':
        source_pages(a.path,work)
        return 0
    dest.mkdir(exist_ok=True,parents=True)
    try:
        if a.action in ('build','run'):
            p=read(a.path)
            save(work/'inputs.json',versions(a.path,p))
            resolved=prepare(a.path,p,work)
            save(work/'build-state.json',dict(returncode=None))
            rc=deck.cmd_build(resolved,dest)
            target=dest/'talk.pptx'
            save(work/'build-state.json',dict(returncode=rc,plan=sha(resolved),output=sha(target) if target.is_file() else None))
            if rc:raise ValueError('Build incomplete, see deck-audit.json. Keep draft and correct the plan.')
            if a.action=='build':
                case=read(a.case) if a.case.is_file() else {}
                save(dest/'result.json',dict(case_id=case.get('case_id'),status='partial',editable_source='talk.pptx',exceptions=['Export and review all pages']))
                return rc
        return check(a.case,a.path,dest,work,a.pdf,started)
    except Exception as exc:
        case=read(a.case) if a.case.is_file() else {}
        fields=case.get('output_contract',{})
        if isinstance(fields,dict):fields=fields.get('properties',fields)
        result={k:None for k in fields if isinstance(k,str)}
        result.update(case_id=case.get('case_id'),status='partial',exceptions=[str(exc)],
                      uncertainty=['Inspect available files before presenting'],change_record=['Stopped at '+a.action],
                      sources=read(work/'inputs.json') if (work/'inputs.json').is_file() else {})
        save(dest/'result.json',result)
        print(type(exc).__name__,str(exc),file=sys.stderr)
        return 1

if __name__=='__main__':sys.exit(main())
