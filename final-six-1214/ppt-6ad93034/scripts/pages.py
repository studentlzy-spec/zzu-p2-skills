"""Join actual slide content with page claims, sources, speaking budget and change history."""
from pathlib import Path
import hashlib,json,sys,re
from pptx import Presentation

def normalized(value):return ' '.join(str(value).split())
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def shapes(items):
    for element in items:
        yield element
        if hasattr(element,'shapes'):yield from shapes(element.shapes)

def inspect(plan,dest):
    data=read(plan)
    deck=dest/'presentation.pptx'
    prs=Presentation(deck)
    pages=[]
    reverse={}
    title_positions={}
    at=0
    issues=[]
    build=read(dest/'deck-audit.json') if (dest/'deck-audit.json').exists() else {}
    if build and build.get('plan_sha256')!=digest(plan):issues.append("Plan changed since build")
    if len(prs.slides)!=data.get('count'):issues.append("Wrong slide count")
    if len(data['slides'])!=len(prs.slides):issues.append("Need one plan row per page")
    for no,slide in enumerate(prs.slides,1):
        if data.get('mode')=='edit':
            spec=next((s for j,s in enumerate(data['slides'],1) if s.get('source_slide',j)==no),{})
        else:spec=data['slides'][no-1] if no<=len(data['slides']) else {}
        items=[]
        for sh in shapes(slide.shapes):
            rec=dict(id=sh.shape_id,name=sh.name,kind=str(sh.shape_type))
            if sh.has_text_frame and sh.text.strip():rec["text"]=sh.text
            if sh.has_table:rec['table']=[[c.text for c in row.cells] for row in sh.table.rows]
            if sh.has_chart:rec["chart_sha256"]=hashlib.sha256(sh.chart.part.blob).hexdigest()
            try:rec['picture_sha256']=hashlib.sha256(sh.image.blob).hexdigest()
            except (AttributeError,ValueError):pass
            items.append(rec)
        actual=normalized(' '.join(x.get('text','')+' '+' '.join(c for row in x.get('table',[]) for c in row) for x in items))
        title=slide.shapes.title
        layout=slide.slide_layout
        if title is not None:
            pt=[round(n/12700,1) if n is not None else None for n in (title.left,title.top,title.width,title.height)]
            title_positions.setdefault(str(layout.part.partname),{}).setdefault(str(pt),[]).append(no)
        notes=slide.notes_slide.notes_text_frame if slide.has_notes_slide else None
        note_text=notes.text if notes else ''
        target=spec.get('must_show',[])
        if isinstance(target,str):target=[target]
        target=list(target)
        if data.get('mode')!='edit':
            target+=[spec.get('title'),spec.get('caption')]+list(spec.get('body') or [])
        missing=[t for t in target if t and normalized(t) not in actual]
        if missing:issues.append(f"Slide {no} check absent wording {missing[:3]}")
        if not note_text.strip():issues.append(f"Slide {no} lacks notes")
        if spec.get('notes') and normalized(spec['notes']) not in normalized(note_text):issues.append(f"Slide {no} notes do not contain planned explanation")
        ev=spec.get('evidence',[])
        if not isinstance(ev,list):ev=[ev]
        ev=[v for v in ev if v and normalized(v)]
        if not ev:issues.append(f"Slide {no} lacks source locators")
        for origin in ev:reverse.setdefault(str(origin),[]).append(no)
        seconds=spec.get('seconds',0)
        if type(seconds)!=int or seconds<=0:issues.append(f"Slide {no} needs a positive duration");seconds=0
        if spec.get('backup'):seconds=0
        focus=spec.get('takeaway') or spec.get('claim') or spec.get("title") or (title.text if title is not None else None)
        pages.append(dict(page=no,backup=bool(spec.get("backup")),role=spec.get('role'),claim=focus,evidence=ev,
            source_slide=spec.get('source_slide'),selection_reason=spec.get('why'),limit=spec.get('limit'),
            caption=spec.get('caption'),transition=spec.get('transition'),notes=note_text,
            start_second=at,end_second=at+seconds,seconds=seconds,
            questions=[q for q in (data.get('questions') or []) if isinstance(q,dict) and q.get('page')==no],
            objects=items,missing_text=missing,layout=str(layout.part.partname),
            master=str(layout.slide_master.part.partname),deviation=spec.get('deviation')))
        at+=seconds
    if 'seconds' in data and at!=data['seconds']:issues.append("Total talk time differs from plan")
    audit=dict(status='partial' if issues else 'ok',issues=issues,plan_sha256=digest(plan),pptx_sha256=digest(deck),
        mode=data.get('mode'),audience=data.get('audience'),goal=data.get('goal'),seconds=at,
        title_boxes_pt_by_layout=title_positions,pages=pages,source_to_pages=reverse,
        source_files=build.get('sources',{}),edits=build.get('changes',[]),omissions=data.get('omission_reasons'),
        scope='Planned anchors and actual content. Review scientific meaning, any mixed title positions, figure labels, timing and readability in the rendered slides.')
    (dest/'pages.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding="utf8")
    print(audit['status'],len(pages),'slides,',len(reverse),'source entries,',at,'s',issues[:6])
    return int(bool(issues))
if __name__=='__main__':sys.exit(inspect(*map(Path,sys.argv[1:3])))
