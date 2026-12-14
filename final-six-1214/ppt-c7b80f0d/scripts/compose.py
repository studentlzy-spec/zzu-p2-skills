"""Build and verify a deck against page-local source material and an actual export."""
from pathlib import Path
import argparse,json,hashlib,re,sys,shutil,subprocess
from copy import deepcopy
from pptx import Presentation
import ppt_kit as kit

def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
def norm(s):return re.sub(r'\s+','',str(s)).replace('−','-').casefold()

def inspect_evidence(source,plan,work,issues):
    if source.suffix.lower()=='.pdf':
        import fitz
        doc=fitz.open(source)
        pages=[p.get_text() for p in doc]
    else:doc=None;pages=source.read_text(encoding='utf-8-sig').split('\f')
    index=[];clock=0
    for i,row in enumerate(plan['pages'],1):
        e=row.get('evidence') or {}
        loc=e.get('source','')
        pg=e.get('pdf_page',1 if not doc else None)
        snippet=e.get('quote','')
        if type(pg)!=int or not 1<=pg<=len(pages):raise ValueError(f'Slide {i}: missing physical page')
        full=norm(pages[pg-1])
        if not loc or not e.get('claim') or not row.get('title'):issues.append(f'Slide {i}: specify location, claim and headline')
        if not norm(snippet) or norm(snippet) not in full:
            issues.append(f'Slide {i}: verify quote against the actual page, including OCR')
        for v in e.get('values',[]):
            if not norm(v) or norm(v) not in norm(snippet):issues.append(f'Slide {i}: supplied numeric token not in excerpt: {v}')
        if not row.get('notes'):issues.append(f'Slide {i}: add a real explanation')
        notes=row.get('notes',[]);notes=[notes] if isinstance(notes,str) else list(notes)
        seconds=row.get('seconds')
        if type(seconds)!=int or seconds<=0:issues.append(f'Slide {i}: positive speaking time needed');seconds=0
        marker=f'p. {pg} / {loc}' if doc else loc
        notes.append(f'[{clock}–{clock+seconds} s] {marker}')
        if e.get('limit'):notes.append(str(e['limit']))
        if row.get('transition'):notes.append(str(row['transition']))
        if row.get('table') or e.get('clip'):
            body=row.get('bullets',[])
            if isinstance(body,str):body=[body]
            if norm(loc) not in norm(' '.join(body)):row['bullets']=body+[marker]
        row['notes']=notes
        item=dict(slide=i,claim=e.get('claim'),source=marker,excerpt=snippet,seconds=seconds,start=clock,end=clock+seconds,limit=e.get('limit'))
        clock+=seconds
        if e.get('clip') is not None:
            if not doc or row.get('picture'):raise ValueError(f'Slide {i}: crop needs PDF and a free image slot')
            area=fitz.Rect(e['clip']);page=doc[pg-1]
            if area.is_empty or not page.rect.contains(area):raise ValueError(f'Slide {i}: crop beyond page')
            image=page.get_pixmap(clip=area,dpi=200,alpha=False)
            if image.is_unicolor:raise ValueError(f'Slide {i}: crop is empty')
            path=work/f'panel-{i}.png';image.save(path)
            item.update(crop=list(area),panel_sha256=sha(path))
            row['picture']=dict(path=str(path.resolve()))
            if row.get('picture_box'):row['picture']['box']=row['picture_box']
        index.append(item)
    if doc:doc.close()
    seconds=plan.get('seconds',round(float(plan.get('duration_min',0))*60))
    if clock!=seconds:issues.append(f'Speaking time {clock} vs requested {seconds}')
    return index

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('stage',choices=['build','verify','run'])
    for k in ['spec','paper','template','case','work','out','pdf']:
        ap.add_argument('--'+k,type=Path,required=k!='pdf')
    a=ap.parse_args();out=a.out;work=a.work
    out.mkdir(parents=True,exist_ok=True);work.mkdir(parents=True,exist_ok=True)
    case=read(a.case);plan=read(a.spec)
    target=out/plan.get('deck_name','presentation.pptx')
    if target.parent!=out or target.suffix.lower()!='.pptx' or target.resolve()==a.template.resolve():
        raise ValueError('Use a new .pptx name in output only')
    issues=[];result=dict(status='partial',case_id=case.get('case_id',case.get('id')),exceptions=issues,
        uncertainty=plan.get('uncertainty',[]),sources=[dict(file=a.paper.name,sha256=sha(a.paper))],artifacts={})
    try:
        if not result['case_id'] or not plan.get('audience') or not plan.get('pages'):raise ValueError('Need case_id, audience, pages')
        if len(plan['pages'])!=plan.get('slide_count'):issues.append('Slide count differs from plan')
        for key in ['audience','seconds','slide_count']:
            if key in case and case[key]!=plan.get(key):issues.append('Check original case field '+key)
        source_id={k:sha(getattr(a,k)) for k in ['paper','spec','template','case']}
        evidence=inspect_evidence(a.paper,plan,work,issues)
        if a.stage!='verify':
            log=kit.build(str(a.template),plan,str(target),str(a.spec.resolve().parent))
            save(work/'build.json',dict(inputs=source_id,deck=sha(target),log=log))
        record=read(work/'build.json')
        if record['inputs']!=source_id or record['deck']!=sha(target):raise ValueError('Inputs or output changed since the build')
        issues.extend(record['log']['warnings'])
        deck=Presentation(target)
        if len(deck.slides)!=len(plan['pages']):issues.append('Deck count differs from plan')
        for i,(sl,row,entry) in enumerate(zip(deck.slides,plan['pages'],evidence),1):
            text='\n'.join(sh.text for sh in sl.shapes if sh.has_text_frame)
            table=[[[c.text for c in r.cells] for r in sh.table.rows] for sh in sl.shapes if sh.has_table]
            if row.get('table'):
                head,rows=kit._norm_table_spec(row['table'])
                if ([head]+rows if head else rows) not in table:issues.append(f'Slide {i}: table values changed')
            if 'panel_sha256' in entry and not any(hashlib.sha256(sh.image.blob).hexdigest()==entry['panel_sha256'] for sh in sl.shapes if hasattr(sh,'image')):
                issues.append(f'Slide {i}: figure is missing or changed')
            if norm(row['title']) not in norm(text) or not sl.has_notes_slide or norm(entry['source']) not in norm(sl.notes_slide.notes_text_frame.text):
                issues.append(f'Slide {i}: title or evidence missing')
            entry['layout']=str(sl.slide_layout.part.partname)
            entry['master']=str(sl.slide_layout.slide_master.part.partname)
        save(out/'map.json',evidence)
        result.update(slide_count=len(deck.slides),audience=plan['audience'],content_map=evidence,evidence_map=evidence,editable_source=str(target),
          change_record=[dict(action='compose',inputs=source_id,output=sha(target))],compliance_checks=record['log'])
        result['artifacts'].update(pptx=str(target),map=str(out/'map.json'))
        if a.stage=='run':
            office=shutil.which('soffice') or shutil.which('libreoffice')
            if not office:raise ValueError('Export this exact deck using the available renderer and use verify --pdf')
            subprocess.run([office,'--headless','-env:UserInstallation='+(work/'profile').resolve().as_uri(),'--convert-to','pdf','--outdir',str(out.resolve()),str(target.resolve())],check=True,timeout=120)
        if a.stage=='build':issues.append('Export the PPTX and review all slides with verify --pdf')
        else:
            import fitz
            pdf=a.pdf or target.with_suffix('.pdf')
            with fitz.open(pdf) as doc:
                if len(doc)!=len(deck.slides):issues.append('PDF count mismatch')
                previews=[]
                for i,(page,row) in enumerate(zip(doc,plan['pages']),1):
                    plain=norm(page.get_text())
                    for txt in [row['title']]+row.get('must_show',[]):
                        if norm(txt) not in plain:issues.append(f'Page {i}: export text not confirmed: {txt}')
                    dest=out/f'slide-{i:02d}.png'
                    page.get_pixmap(dpi=120,alpha=False).save(dest)
                    previews.append(str(dest))
            result.update(export_artifact=str(pdf),previews=previews)
            result['artifacts'].update(pdf=str(pdf),previews=previews)
            result['status']='ok' if not issues else 'partial'
    except Exception as err:issues.append(str(err))
    fields=case.get('output_contract',{}) if a.stage!='build' else {}
    if isinstance(fields,dict) and isinstance(fields.get('properties'),dict):fields=fields['properties']
    for k in fields:
        if isinstance(k,str) and k not in result:
            result[k]=plan.get('contract_values',{}).get(k)
            if result[k] is None:issues.append('Missing output field '+k);result['status']='partial'
    save(out/'result.json',result);print(result['status'],issues)
    return int(bool(issues) and not (a.stage=='build' and len(issues)==1 and issues[0].startswith('Export the PPTX')))
if __name__=='__main__':sys.exit(main())
