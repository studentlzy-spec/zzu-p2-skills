"""Put audience choices, actual time checkpoints and evidence-based answers in notes."""
def norm(s):return ''.join(str(s).split())

def prepare(p,a,issues):
    total=p['slot_seconds'];qa=p.get('qa_seconds',0);buffer=p.get('buffer_seconds',0)
    if any(type(t)!=int or t<0 for t in [total,qa,buffer]) or total<=0:raise ValueError('Use integer seconds')
    if not p.get('audience') or not p.get('goal'):raise ValueError('Specify audience and a concrete goal')
    if a.source:
        import fitz
        from hashlib import sha256
        with fitz.open(a.source) as doc:
            for i,page in enumerate(p['pages'],1):
                e=page['evidence']
                n=e['source_page']
                if type(n)!=int or not 1<=n<=len(doc):raise ValueError(f'Slide {i}: source page out of range')
                pg=doc[n-1]
                if not e.get('quote') or norm(e['quote']) not in norm(pg.get_text()):
                    issues.append(f'Slide {i}: verify source wording on physical page {n}')
                if e.get('clip'):
                    rect=fitz.Rect(e['clip'])
                    if rect.is_empty or not pg.rect.contains(rect) or 'figure_idx' not in page:
                        raise ValueError('Choose a valid PDF rectangle and a figure slot')
                    pix=pg.get_pixmap(clip=rect,dpi=210,alpha=False)
                    if pix.is_unicolor:raise ValueError('Panel is blank')
                    data=pix.tobytes('png')
                    f=a.out.resolve()/f'evidence-{i:02d}.png'
                    if a.action=='build':f.write_bytes(data)
                    if f.read_bytes()!=data:raise ValueError('Panel differs from source')
                    page['picture']={'path':str(f)}
                    e['panel_sha256']=sha256(data).hexdigest()
    budget=[];elapsed=0
    questions=p.get('qa_prep',[])
    if not questions and not p.get('no_questions_reason'):
        issues.append('Add likely questions with answer boundaries, or explain why questions are excluded')
    for k,q in enumerate(questions,1):
        if type(q.get('page'))!=int or not 1<=q['page']<=len(p['pages']):raise ValueError(f'Q{k}: invalid evidence page')
        if not all(q.get(t) for t in ('question','answer_point','source','limit')):raise ValueError(f'Q{k}: incomplete answer')
    for i,page in enumerate(p['pages'],1):
        sec=page['seconds'];backup=page.get('backup',False)
        if type(sec)!=int or sec<0 or (sec==0)!=bool(backup):
            raise ValueError(f'Slide {i}: use zero seconds for backup slides only')
        if not all(page.get(t) for t in ('role','why','transition','limit','notes','evidence')):
            issues.append(f'Page {i}: state role, audience need, transition, claim boundary and speaking notes')
        start=elapsed;elapsed+=sec
        budget.append(dict(page=i,backup=backup,start=start,end=elapsed,seconds=sec))
        text=page.get('notes','')
        if isinstance(text,list):text='\n'.join(text)
        lines=[('备份页' if backup else f'{start//60}:{start%60:02d}–{elapsed//60}:{elapsed%60:02d}'),
               text,'听众需要 · '+page.get('why',''),'边界 · '+page.get('limit',''),
               '过渡 · '+page.get('transition',''),'依据 · '+page['evidence']['source']]
        for q in questions:
            if q['page']==i:
                lines.extend([q['question'],q['answer_point'],q['limit'],q['source']])
        page['notes']='\n'.join(lines)
    if elapsed+qa+buffer!=total:issues.append(f'Budget mismatch: {elapsed} talk + {qa} questions + {buffer} buffer vs {total} seconds')
    return dict(time_budget=dict(slot=total,talk=elapsed,questions=qa,buffer=buffer,pages=budget),
                audience=p['audience'],goal=p['goal'],questions=questions)

def inspect(p,a,deck,rows,context,issues):
    for q in context['questions']:
        if any(norm(q[k]) not in norm(rows[q['page']-1]['notes']) for k in ('question','answer_point','source','limit')):
            issues.append('Missing Q&A in notes on page '+str(q['page']))
    context['outline']=[]
    for i,(page,row) in enumerate(zip(p['pages'],rows),1):
        shown=' '.join(row['visible'])
        for t in page['evidence'].get('must_show',[]):
            if norm(t) not in norm(shown):issues.append(f'Page {i}: missing evidence or qualifier {t}')
        context['outline'].append(dict(role=row['role'],why=page['why'],claim=row['evidence']['claim'],
           transition=page['transition'],limit=page['limit'],seconds=page['seconds']))
    return context
