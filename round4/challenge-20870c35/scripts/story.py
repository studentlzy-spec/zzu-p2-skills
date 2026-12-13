"""Audit talk decisions against actual speaker notes, pages, source locators and timing."""
from pathlib import Path
import json, hashlib
import pace,rehearse

def clean(value):return ' '.join(str(value or '').split())
def stamp(sec):return f'{sec//60:02d}:{sec%60:02d}'

def prepare(path,plan):
    """Resolve additional text, image and Office sources alongside the main PDF."""
    for slide in plan['slides']:
        for ref in slide.get('materials',[]):
            item=(path.parent/ref['file']).resolve()
            ref['file']=str(item)
            if item.is_file():ref['sha256']=hashlib.sha256(item.read_bytes()).hexdigest()

def external(mat,errors,no,body):
    f=Path(mat['file'])
    key=f'Page {no} source {f.name}: '
    if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest()!=mat.get('sha256'):
        errors.append(key+'missing or changed original');return
    if not mat.get('locator') or not mat.get('basis'):errors.append(key+'supply locator and relevance')
    if f.suffix.lower() in ('.md','.txt','.tsv','.csv','.json'):
        lines=f.read_text(encoding='utf-8-sig').splitlines()
        a=mat.get('start',1);b=mat.get('end',len(lines))
        if not 1<=a<=b<=len(lines):errors.append(key+'line out of bounds');return
        source=clean(' '.join(lines[a-1:b]))
        if not clean(mat.get('quote')) or clean(mat['quote']) not in source:errors.append(key+'unmatched quote')
        for token in mat.get('values',[]):
            from anchors import _tok
            if not _tok(source,str(token)) or not _tok(body,str(token)):errors.append(key+'check visible value '+str(token))
    elif not mat.get('observation'):errors.append(key+'record the actual object or visual observation')

def inspect(plan,actual,dest):
    """Create a stage-ready outline, marking decisions the program cannot adjudicate."""
    p=json.loads(plan.read_text(encoding='utf8'))
    rehearse.audit(plan,dest)
    rehearsal=json.loads((dest/'rehearsal.json').read_text(encoding='utf8'))
    timing=pace.estimate(p)
    issues=list(rehearsal['issues'])+timing['issues']
    import native
    chart_rows,chart_issues=native.check(dest/'talk.pptx',p)
    issues.extend(chart_issues)
    advice=list(timing['advice'])
    if not p.get('audience_needs'):advice.append('Record prior knowledge and likely objections, then justify a change in ordering.')
    audience=p.get('audience')
    qtime=p.get('qa_seconds',0)
    if type(qtime)!=int or qtime<0:issues.append('Provide nonnegative integer discussion time');qtime=0
    clock=p['seconds']+qtime
    if p.get('slot_seconds',clock)!=clock:issues.append('Check total slot, main talk and discussion durations')
    script=['# '+str(p.get('goal') or 'Talk'),str(audience),clean(p.get('audience_needs')),
            f"Main {stamp(p['seconds'])}  /  Discussion {stamp(qtime)}",'']
    cards=[]
    seen={}
    for no,(page,row,budget) in enumerate(zip(p['slides'],actual['pages'],timing['per_page']),1):
        key=f'Page {no}: '
        recorded=clean(row['notes'])
        body=clean(' '.join(sh.get('text','') for sh in row['objects']))
        for field in ('role','why','takeaway','transition','limit'):
            if not page.get(field):issues.append(key+'missing '+field)
        if not page.get('strength'):advice.append(key+'specify evidence strength and alternative explanation')
        if not page.get('materials') and not page.get('anchors') and not p.get('source'):
            issues.append(key+'attach a real paper anchor, material or source slide')
        for m in page.get('materials',[]):external(m,issues,no,body)
        if not page.get('backup'):
            for pre in page.get('after',[]):
                if type(pre)!=int or pre<1 or pre>=no or p['slides'][pre-1].get('backup'):
                    issues.append(key+'prerequisite is not an earlier main page: '+str(pre))
        point=clean(page.get('takeaway'))
        if point in seen and not page.get('recap'):advice.append(key+'repeats the takeaway of '+str(seen[point]))
        seen[point]=no
        if p['mode']!='edit':
            for field in ('takeaway','transition','limit'):
                if clean(page.get(field)) not in recorded:issues.append(key+'missing '+field+' in actual notes')
        questions=row.get('questions',[])
        for q in questions:
            if p['mode']!='edit' and any(clean(q.get(k)) not in recorded for k in ('question','answer','ref')):
                issues.append(key+'missing actual Q&A or source in presenter view')
            if q.get('backup_page'):
                b=q['backup_page']
                if type(b)!=int or not 1<=b<=len(p['slides']) or not p['slides'][b-1].get('backup'):
                    issues.append(key+'missing backup destination')
        card=dict(page=no,headline=row['claim'],why=page.get('why'),role=row['role'],strength=page.get('strength'),
                  after=page.get('after',[]),audience_cue=page.get('cue'),sources=row['evidence'],materials=page.get('materials',[]),
                  questions=questions,limit=row['limit'],timing=budget,start=row['start_second'],end=row['end_second'])
        from claims import examine
        wording=examine(page,row,no)
        card['claim_review']=wording
        issues.extend(wording['issues'])
        cards.append(card)
        span='Backup' if page.get('backup') else stamp(card['start'])+'–'+stamp(card['end'])
        script.extend([f"## {span} · {no} · {row['claim']}",clean(page.get('cue')),clean(page.get('notes')),
                    clean(page.get('transition')),'Evidence  /  '+' · '.join(map(str,row['evidence'])),
                    'Boundary  /  '+clean(page.get('limit'))])
        for q in questions:script.append('Q  '+clean(q.get('question'))+'\n\nA  '+clean(q.get('answer'))+'  ·  '+clean(q.get('ref')))
        script.append('')
    if not p.get('decisions'):advice.append('Keep an inclusion and exclusion rationale for the audience and time box.')
    report=dict(status='partial' if issues else 'ok',issues=issues,advice=advice,audience=audience,goal=p.get('goal'),
        audience_needs=p.get('audience_needs'),decisions=p.get('decisions',[]),clock_seconds=clock,qa_seconds=qtime,
        main_seconds=p['seconds'],charts=chart_rows,pages=cards,pacing=timing,scope='Estimated time is not an observation. Inspect real slide content, sources and scientific wording.')
    (dest/'speaker-cues.md').write_text('\n\n'.join(v for v in script if v),encoding='utf8')
    (dest/'story.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
    return report
