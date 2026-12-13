"""Bind an explicit visual review to the actual deck, PDF and per-page PNGs."""
from pathlib import Path
import hashlib,json
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def audit(deck,work,render,n):
    problems=[]
    draft={'pptx_sha256':sha(deck),'pdf_sha256':render.get('pdf_sha256'),'pages':[],'unresolved':[]}
    pdf=deck.with_suffix('.pdf')
    if not pdf.is_file() or sha(pdf)!=draft['pdf_sha256']:problems.append('No matching PDF export')
    if render.get('source_sha256')!=draft['pptx_sha256']:problems.append('Stale render')
    for i in range(1,n+1):
        name=f'page-{i:02}.png'
        png=deck.parent/name
        digest=sha(png) if name in render['files'] and png.is_file() else None
        if not digest:problems.append('Missing '+name)
        draft['pages'].append(dict(page=i,file=name,png_sha256=digest,layout='',evidence=''))
    (work/'review-template.json').write_text(json.dumps(draft,ensure_ascii=False,indent=2),encoding='utf8')
    p=work/'review.json'
    try:
        if not p.is_file():raise ValueError('Inspect all PNGs and complete review.json from review-template.json')
        note=json.loads(p.read_text(encoding='utf-8-sig'))
        if any(note.get(k)!=draft[k] for k in ('pptx_sha256','pdf_sha256')):problems.append('Review is for an older deck or PDF')
        if not isinstance(note.get('unresolved'),list):problems.append('Supply unresolved list')
        else:problems.extend('Review: '+str(x) for x in note['unresolved'])
        rows=note['pages']
        if not isinstance(rows,list) or len(rows)!=n:problems.append('Incomplete review page count')
        for expected,row in zip(draft['pages'],rows):
            key='Page '+str(expected['page'])+': '
            if type(row.get('page'))!=int or any(row.get(k)!=expected[k] for k in ('page','file','png_sha256')):
                problems.append(key+'wrong review order or version')
            for field in ('layout','evidence'):
                value=row.get(field)
                if not isinstance(value,str) or value.strip().lower() in ('','yes','ok','pass','checked','通过','无','未检查','todo','n/a','待填'):
                    problems.append(key+'record a concrete '+field+' observation')
    except (ValueError,KeyError,TypeError,AttributeError,OSError) as exc:
        note={}
        problems.append('Review incomplete: '+str(exc))
    return dict(status='partial' if problems else 'ok',issues=problems,observations=note,
                scope='Verifies coverage and version identity. Observations still require expert judgement.')
