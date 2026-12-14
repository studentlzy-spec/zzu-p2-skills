"""Locate the supplied paper, preserve source-page evidence and export requested panels."""
from pathlib import Path
from hashlib import sha256
import re

def norm(v):
    return ''.join(str(v).split()).replace('−','-').replace('\u00ad','')

def token(t,v):
    return bool(norm(v) and re.search(r'(?<![\d+\-])(?<!\d[.,])'+re.escape(norm(v))+r'(?!\d)',norm(t)))

def prepare(p,a,issues):
    import fitz
    if not a.source:raise ValueError('Provide the actual paper PDF with --source')
    loc=[]
    with fitz.open(a.source) as doc:
        for i,page in enumerate(p['pages'],1):
            e=page['evidence']
            n=e['source_page']
            if type(n)!=int or not 1<=n<=len(doc):raise ValueError(f'Slide {i}: invalid physical source page')
            pg=doc[n-1]
            text=pg.get_text()
            quote=e.get('quote','')
            if not norm(quote) or norm(quote) not in norm(text):
                issues.append(f'Slide {i}: recheck quotation on physical page {n}. Scans need visual transcription.')
            if not e.get('strength'):issues.append(f'Slide {i}: describe evidential strength')
            item=dict(slide=i,pdf_page=n,locator=e['source'],quote=quote,claim=e['claim'],
                      strength=e.get('strength'),values=e.get('values',[]))
            for value in item['values']:
                if not token(quote,value):issues.append(f'Slide {i}: check {value} against quote')
            if e.get('clip'):
                rect=fitz.Rect(e['clip'])
                if rect.is_empty or not pg.rect.contains(rect):raise ValueError('Invalid clip on page '+str(n))
                if 'figure_idx' not in page:raise ValueError('Map the panel to figure_idx in the chosen layout')
                pix=pg.get_pixmap(clip=rect,dpi=210,alpha=False)
                if pix.is_unicolor:raise ValueError('Blank crop on source page '+str(n))
                data=pix.tobytes('png'); f=a.out.resolve()/f'paper-panel-{i:02d}.png'
                if a.action=='build':f.write_bytes(data)
                if f.read_bytes()!=data:raise ValueError('Panel changed, rebuild from the source PDF')
                page['picture']={'path':str(f)}
                item.update(clip=list(rect),panel=f.name,panel_sha256=sha256(data).hexdigest())
            loc.append(item)
    return loc

def inspect(p,a,deck,rows,context,issues):
    for row,ref in zip(rows,context):
        idx=row['page'];shown='\n'.join(row['visible'])
        for val in ref['values']:
            if not token(shown,val):issues.append(f'Page {idx}: check visible value and units {val}')
        for term in row['evidence'].get('must_show',[]):
            if norm(term) not in norm(shown):issues.append(f'Page {idx}: missing caption or scope {term}')
        if not row['role']:issues.append(f'Page {idx}: define a narrative role')
        if norm(ref['locator']) not in norm(shown+row['notes']):issues.append(f'Page {idx}: put locator on slide or in notes')
    return dict(mapping=context,outline=[dict(role=r['role'],claim=r['evidence']['claim']) for r in rows],
                limitations=p.get('uncertainty',[]),scope='Exact source text and page checks. Visually compare legends, crops, balanced conclusions and unlisted numbers.')
