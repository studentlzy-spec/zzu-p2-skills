"""Bounded edit, adaptation or new presentation, with original-to-output verification."""
import argparse, hashlib, json, sys, time
from pathlib import Path
import fitz
from pptx import Presentation
import deck, compare, proof, finish, pages, anchors, revise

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
    for key in ('template','source','paper','workorder'):
        if p.get(key):p[key]=str(resolve(path,p[key]))
    if p['mode'] in ('new','adapt') and not p.get('template') and not p.get('allow_default_template'):
        raise ValueError('Use the provided master. Only set allow_default_template for an untemplated request.')
    if p['mode']=='edit' and any(sp.get('source_slide',n)!=n for n,sp in enumerate(p['slides'],1)):
        raise ValueError('Keep one row per page in original order for edit mode')
    for n,sp in enumerate(p['slides'],1):
        for m in sp.get('materials',[]):m['file']=str(resolve(path,m['file']))
        if sp.get('from_picture_id') is not None:
            if p['mode']!='adapt' or sp.get('figure'):raise ValueError('Extract picture from an adaptation source only')
            old=Presentation(p['source']).slides[sp['source_slide']-1]
            shape,=[sh for sh in old.shapes if sh.shape_id==sp['from_picture_id']]
            if any((shape.crop_top,shape.crop_left,shape.crop_right,shape.crop_bottom)):
                raise ValueError('Review original crop boundaries and deliberately retain the panel')
            fig=work/f"source-{n}.{shape.image.ext}"
            fig.write_bytes(shape.image.blob);sp['figure']=str(fig.resolve())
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
        refs.extend(m['locator'] for m in sp.get('materials',[]) if m.get('locator'))
        if sp.get('source_slide'):refs.append(Path(p['source']).name+' slide '+str(sp['source_slide']))
        if refs:sp.setdefault('evidence',refs)
    save(work/'resolved.json',p)
    return work/'resolved.json'

def check(case_path,path,dest,work,external,started):
    original=read(path)
    p=read(work/'resolved.json')
    target=dest/'presentation.pptx'
    issues=[]
    if read(work/'build-id.json')!=dict(deck=sha(target),case=sha(case_path),plan=sha(work/'resolved.json')):
        issues.append('PPTX, case or resolved plan differs from the saved build. Inspect before continuing.')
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
        if p.get('paper') and not rec['anchors'] and not slide.get('materials'):issues.append(f'Page {i}: supply a source locator')
        if slide.get('figure'):
            expected=sha(Path(slide['figure']))
            rec['verified_media']=[o['id'] for o in rec['objects'] if o.get('picture_sha256')==expected]
            if not rec['verified_media']:issues.append(f'Page {i}: different picture from source')
            if not slide.get('caption'):issues.append(f'Page {i}: add visible panel identification')
        if slide.get('notes') and slide.get('notes') in [slide.get('title'),' '.join(slide.get('body',[]))]:
            issues.append(f'Page {i}: speaker notes repeat visible text')
        for src in rec['anchors']:
            if not src.get('role') or not src.get('basis'):issues.append(f'Page {i}: explain source role and why the evidence supports this claim')
    protection=revise.inspect(target,p,read(case_path),issues)
    protection.update(case_sha256=sha(case_path),inputs=read(work/'inputs.json'),pptx_sha256=sha(target),
                      diff_file='comparison.json',rollback='Keep frozen inputs. Remove the affected operation in a copy of plan.json and rebuild to a fresh folder.')
    save(dest/'revision.json',protection)
    save(dest/'plan.json',original)
    timeline=[dict(page=r['page'],start=r['start_second'],end=r['end_second'],seconds=r['seconds'],role=r['role'],transition=r['transition']) for r in page_map['pages']]
    save(dest/'timing.json',dict(audience=p.get('audience'),seconds=page_map['seconds'],plan=timeline))
    page_map['paper_sha256']=sha(Path(p['paper'])) if p.get('paper') else None
    page_map['issues']=list(issues)
    page_map['status']='partial' if issues else 'ok'
    save(dest/'pages.json',page_map)
    proof.render(target,dest,external)
    rendered=read(dest/'render-audit.json')
    issues.extend(rendered['issues'])
    import consistency
    match=consistency.audit(target,p,dest/'presentation.pdf' if 'presentation.pdf' in rendered['files'] else None)
    save(dest/'template-audit.json',match)
    issues.extend(match['issues'])
    for page in rendered.get('pages',[]):
        if p.get('min_pdf_pt') and (page.get('smallest_text_pt') or 0)<p['min_pdf_pt']-.1:issues.append('Page %s violates minimum exported size'%page['page'])
        if page.get('visual_flags') and not (work/'review.json').exists():issues.append('Page %s needs visual adjudication'%page['page'])
    if p.get('required_fonts'):
        for family in p['required_fonts']:
            if not any(revise.normal(family).lower() in revise.normal(f).lower() for f in rendered.get('fonts',[])):
                issues.append('check target font '+family)
    files={'template_audit':'template-audit.json','revision':'revision.json','plan':'plan.json','timing':'timing.json','editable_source':'presentation.pptx','mapping_file':'pages.json','render_record':'render-audit.json',
           'build_record':'deck-audit.json','template_comparison':'comparison.json'}
    for i,name in enumerate(rendered['files']):
        files['pdf' if name.endswith('.pdf') else 'page_%02d'%(i+1)]=name
    recs=page_map['pages']
    slide_map=[dict(slide=r['page'],claim=r['claim'],role=r['role'],seconds=r['seconds'],limit=r['limit'],
                    anchors=r['anchors'],evidence=r['evidence'],layout=r['layout'],master=r['master'],notes=r['notes'],
                    source_slide=r['source_slide'],start=r['start_second'],end=r['end_second'],source_checks=r['source_checks'],
                    materials=protection['pages'][r['page']-1]['source_materials'],transition=r['transition'],selection_reason=r['selection_reason']) for r in recs]
    fields={'presentation':'presentation.pptx','pptx':'presentation.pptx','editable_source':'presentation.pptx',
        'editable_presentation':'presentation.pptx','page_evidence':slide_map,'content_map':slide_map,
        'evidence_map':slide_map,'slide_map':slide_map,'page_map':slide_map,
        'speaker_notes':[s['notes'] for s in slide_map],'slide_count':len(recs),
        'export_artifact':rendered['files'],'render_checks':rendered,'compliance_checks':rendered,
        'render_record':'render-audit.json','version_record':read(work/'inputs.json'),'exceptions':issues,
        'elapsed_build_or_check_seconds':round(time.monotonic()-started,3)}
    fields.update(export_artifact='presentation.pdf' if 'presentation.pdf' in rendered['files'] else None,
        compliance_checks={'template_audit':'template-audit.json','slot_issues':match['issues'],'review_flags':match['review'],'render':rendered,'template_and_changes':protection,'page_checks':page_map['issues']},
        timing=timeline,plan='plan.json',change_log='revision.json',export_pdf='presentation.pdf' if 'presentation.pdf' in rendered['files'] else None)
    for key,val in p.get('contract_values',{}).items():
        if key not in fields:fields[key]=val
        elif fields[key]!=val:issues.append('Conflicting override of measured field '+key)
    # A visual decision is valid only for the exact exported page set.
    proof_id=dict(pptx_sha256=sha(target),
                  pdf_sha256=sha(dest/'presentation.pdf') if (dest/'presentation.pdf').is_file() else None,
                  pages=[dict(page=i,png_sha256=sha(f),observation="") for i,f in
                         enumerate(sorted(dest.glob("page-*.png")),1)],unresolved=[])
    save(work/'review-template.json',proof_id)
    review=read(work/'review.json') if (work/'review.json').is_file() else {}
    if review:
        if any(review.get(k)!=proof_id[k] for k in ('pptx_sha256','pdf_sha256')):issues.append('Export changed. Repeat visual review.')
        rows=review.get('pages',[])
        if len(rows)!=len(proof_id['pages']) or len(rows)!=len(p['slides']):issues.append('Incomplete review coverage')
        for exp,obs in zip(proof_id['pages'],rows):
            if any(obs.get(k)!=exp[k] for k in ('page','png_sha256')) or str(obs.get('observation') or '').strip().lower() in ('','ok','pass','通过','todo'):
                issues.append('Missing or stale review for page '+str(exp['page']))
        issues.extend(review.get('unresolved',[]))
    elif match['review'] or p.get('require_visual_review'):
        issues.append('Inspect flagged pages and submit review.json for the current exported pages')
    report=dict(kind='slides',summary=p.get('summary') or p.get('goal') or p['slides'][0]['title'],
        issues=list(dict.fromkeys(issues)),files=files,fields=fields,evidence=slide_map,
        sources=read(work/'inputs.json'),change_record=[{'mode':p['mode'],'intent':p.get('changes',[]),'operations':build.get('changes',[]),
        'pages':[{'slide':r['page'],'source':r['source_slide'],'reason':r['reason']} for r in protection['pages']],
        'changes_by_page':'comparison.json','versions':'revision.json'}],
        uncertainty=p.get('uncertainty',[]),visual_review=review or {'scope':'Automated verification only. Inspect every real page image.', 'files':rendered['files']})
    fields['exceptions']=list(dict.fromkeys(issues))
    save(work/'report.json',report)
    return finish.finish(case_path,work/'report.json',dest)

def versions(path,p):
    inputs={'plan':path}
    for key in ('paper','template','source','workorder'):
        if p.get(key):inputs[key]=resolve(path,p[key])
    for i,row in enumerate(p['slides'],1):
        for j,x in enumerate(row.get('materials',[]),1):inputs[f'page{i}_evidence{j}']=resolve(path,x['file'])
        if row.get('figure'):inputs[f'page{i}_panel']=resolve(path,row['figure'])
    return {k:dict(name=f.name,sha256=sha(f)) for k,f in inputs.items()}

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
            if (dest/'presentation.pptx').exists():raise ValueError('Use a fresh output directory to keep previous revisions intact.')
            rc=deck.cmd_build(resolved,dest)
            if (dest/'presentation.pptx').is_file():
                save(work/'build-id.json',dict(deck=sha(dest/'presentation.pptx'),case=sha(a.case),plan=sha(resolved)))
            if a.action=='build':return rc
            if rc:raise ValueError('Build failed. See deck-audit.json.')
        return check(a.case,a.path,dest,work,a.pdf,started)
    except Exception as exc:
        case=read(a.case) if a.case.is_file() else {}
        fields=case.get('output_contract',{})
        if isinstance(fields,dict):fields=fields.get('properties',fields)
        result={k:None for k in fields if isinstance(k,str)}
        result.update(case_id=case.get('case_id'),status='partial',exceptions=[str(exc)],
                      uncertainty=['Inspect available files before presenting'],change_record=['Stopped at '+a.action],
                      sources=read(work/'inputs.json') if (work/'inputs.json').is_file() else {})
        save(dest/('failure.json' if (dest/'result.json').exists() else 'result.json'),result)
        print(type(exc).__name__,str(exc),file=sys.stderr)
        return 1

if __name__=='__main__':sys.exit(main())
