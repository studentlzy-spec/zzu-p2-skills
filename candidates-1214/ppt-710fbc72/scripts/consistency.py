"""Per-page checks against the actual template, selected slots and rendered text."""
from collections import defaultdict
from pathlib import Path
from pptx import Presentation
from pptx.oxml.ns import qn
from lxml import etree as ET
import json,hashlib,re
import fitz
import picturecheck

def box(shape):
    vals=[getattr(shape,k,None) for k in ('left','top','width','height')]
    return None if None in vals else [round(float(v)/12700,2) for v in vals]

def inside(s,t,tol):
    a,b,w,h=s;x,y,u,v=t
    return x-tol<=a and y-tol<=b and x+u+tol>=a+w and y+v+tol>=b+h

def footer(slide,sp,no,dev):
    from deck import ptype
    for kind,text in (('FOOTER',sp.get('footer_text')),('SLIDE_NUMBER',str(no) if sp.get('page_number') else None)):
        if not text:continue
        source=next((x for x in slide.slide_layout.placeholders if ptype(x)==kind),None)
        if source is None:
            dev.append('Missing '+kind+' slot in the actual layout')
            continue
        found=next((x for x in slide.placeholders if x.placeholder_format.idx==source.placeholder_format.idx),None)
        if found is None:
            slide.shapes.clone_placeholder(source)
            found=slide.placeholders[source.placeholder_format.idx]
        found.text_frame.text=str(text)

def theme(master):
    refs=[r for r in master.part.rels.values() if r.reltype.endswith('/theme') and not r.is_external]
    if not refs:return {}
    part=refs[0].target_part
    tree=ET.fromstring(part.blob,parser=ET.XMLParser(resolve_entities=False,no_network=True))
    out={'file':str(part.partname),'sha256':hashlib.sha256(part.blob).hexdigest()}
    for kind in ('majorFont','minorFont'):
        fonts=tree.find('.//'+qn('a:'+kind))
        if fonts is not None:
            out[kind]={el.get('script') or ET.QName(el).localname:el.get('typeface') for el in fonts if el.get('typeface')}
    colors=tree.find('.//'+qn('a:clrScheme'))
    if colors is not None:
        out['colors']={ET.QName(c).localname:(c[0].get('lastClr') or c[0].get('val')) for c in colors if len(c)}
    return out

def rgb(v):return '#%06X'%(int(v)&0xffffff)
def ratio(fg,bg):
    def lum(s):
        x=[int(s.lstrip('#')[i:i+2],16)/255 for i in (0,2,4)]
        return .2126*channel(x[0])+.7152*channel(x[1])+.0722*channel(x[2])
    def channel(v):return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
    a,b=sorted((lum(fg),lum(bg)))
    return round((b+.05)/(a+.05),2)

def audit(target,plan,pdf):
    from deck import ptype
    import figure_proof
    out=Presentation(target)
    template=Presentation(plan['template']) if plan.get('template') else None
    issues=[];review=[];pages=[];stack=defaultdict(dict)
    tol=float(plan.get('slot_tolerance_pt',1))
    if not template and not plan.get('allow_default_template'):issues.append('No real target template supplied')
    if template and (template.slide_width,template.slide_height)!=(out.slide_width,out.slide_height):
        issues.append('Page dimensions differ from target template')
    vision=picturecheck.audit(out,plan.get('aspect_tolerance',.015))
    issues.extend(vision['issues']);review.extend(vision['review'])
    for pic in vision['pictures']:
        if plan.get('min_ppi') and pic['effective_ppi'] and min(pic['effective_ppi'])<plan['min_ppi']:
            issues.append('Low effective PPI on page '+str(pic['page']))
    doc=fitz.open(pdf) if pdf and Path(pdf).is_file() else None
    proofs=[]
    for no,slide in enumerate(out.slides,1):
        sp=plan['slides'][no-1] if no<=len(plan['slides']) else {}
        layout=slide.slide_layout
        ref=layout
        if template is not None:
            if 'layout' in sp:ref=template.slide_masters[sp.get('master_index',0)].slide_layouts[sp['layout']]
            else:ref=next((l for m in template.slide_masters for l in m.slide_layouts if str(l.part.partname)==str(layout.part.partname)),None)
            if ref is None or (ref.name,ref.part.partname,ref.slide_master.part.partname)!=(layout.name,layout.part.partname,layout.slide_master.part.partname):
                issues.append(f'Page {no} does not inherit the requested master and layout')
            if ref is None:ref=layout
        actual={};expected={x.placeholder_format.idx:x for x in ref.placeholders}
        for sh in slide.placeholders:
            idx=sh.placeholder_format.idx
            if idx in actual:issues.append(f'Page {no} duplicate slot {idx}')
            target_slot=expected.get(idx)
            current=box(sh);want=box(target_slot) if target_slot is not None else None
            typ=ptype(sh)
            actual[idx]=dict(kind=typ,target_box_pt=want,box_pt=current,id=sh.shape_id,
                contains='chart' if sh.has_chart else 'text' if sh.has_text_frame and sh.text.strip() else 'picture' if hasattr(sh,'image') else 'empty')
            if target_slot is None:issues.append(f'Page {no} unknown slot {idx}')
            elif current and want:
                if not inside(current,want,tol):issues.append(f'Page {no} shape {sh.shape_id} leaves slot {idx}')
                if typ in ('TITLE','CENTER_TITLE','FOOTER','SLIDE_NUMBER'):
                    if max(abs(a-b) for a,b in zip(current,want))>tol:issues.append(f'Page {no} shifted {typ} relative to template')
                    key=str(layout.part.partname)+' / '+str(idx)
                    stack[key].setdefault(str(current),[]).append(no)
            else:review.append(f'Page {no} check unresolved slot geometry {idx}')
        for key in ('title_idx','body_idx','figure_idx'):
            idx=sp.get(key)
            if idx is None:continue
            if type(idx) is not int or idx not in actual or idx not in expected:
                issues.append(f'Page {no} {key} missing at {idx}')
                continue
            item=actual[idx]
            kind='text' if key!='figure_idx' else ('chart' if sp.get('chart') or sp.get('source_chart_id') is not None else 'picture')
            if item['contains']!=kind or item['kind']!=ptype(expected[idx]):
                issues.append(f'Page {no} {key} wrong content type at {idx}')
            if key!='figure_idx':
                text=sp.get('title' if key=='title_idx' else 'body','')
                if isinstance(text,list):text='\n'.join(map(str,text))
                ph=slide.placeholders[idx]
                if not ph.has_text_frame or ph.text.strip()!=str(text).strip():
                    issues.append(f'Page {no} {key} wrong text at {idx}')
        if sp.get('title') and not any(x['kind'] in ('TITLE','CENTER_TITLE','VERTICAL_TITLE') and x['contains']=='text' for x in actual.values()):
            if not sp.get('slot_exception'):issues.append(f'Page {no} lacks inherited title or approved exception')
        for typ,val in [('FOOTER',sp.get('footer_text')),('SLIDE_NUMBER',str(no) if sp.get('page_number') else None)]:
            if val and not any(ptype(sh)==typ and sh.text.strip()==str(val).strip() for sh in slide.placeholders):
                issues.append(f'Page {no} check {typ} text or numbering')
        for k,v in plan.get('role_layouts',{}).items():
            if sp.get('role')==k and v!=[sp.get('master_index',0),sp.get('layout')]:
                issues.append(f'Page {no} role {k} layout differs from requested rule')
        typography=[]
        if doc is not None and no<=len(doc):
            page=doc[no-1]
            for shape in slide.shapes:
                if not (shape.has_chart or hasattr(shape,'image')):continue
                try:
                    item,miss,manual=figure_proof.inspect(page,shape,sp)
                    proofs.append(dict(page=no,**item))
                    issues.extend(f'Page {no}: '+msg for msg in miss)
                    review.extend(f'Page {no}: '+msg for msg in manual)
                except Exception as exc:
                    review.append(f'Page {no}: inspect unverified figure {shape.shape_id}: {exc}')
            for block in page.get_text('dict')['blocks']:
                for ln in block.get('lines',[]):
                    for span in ln['spans']:
                        if not span['text'].strip():continue
                        item=dict(text=span['text'][:90],font=span['font'],pt=round(span['size'],2),
                                  color=rgb(span['color']),box_pt=[round(x,2) for x in span['bbox']])
                        if sp.get('uniform_background'):
                            item['contrast']=ratio(item['color'],sp['uniform_background'])
                            if item['contrast']<plan.get('contrast_floor',3):review.append(f'Page {no} confirm contrast: '+item['text'][:32])
                        floor=sp.get('min_pdf_pt',plan.get('min_pdf_pt'))
                        if floor is not None and item['pt']+.05<float(floor):
                            issues.append(f"Page {no}: {item['pt']} pt below required {floor} pt: "+item['text'][:30])
                        elif floor is None and item['pt']<7:
                            review.append(f"Page {no}: inspect unusually small {item['pt']} pt text "+item['text'][:30])
                        typography.append(item)
            required=sp.get('must_render',[])
            text=''.join(page.get_text().split())
            for a in required:
                if ''.join(str(a).split()) not in text:issues.append(f'Page {no} missing text on PDF: {a}')
        pages.append(dict(page=no,role=sp.get('role'),layout=layout.name,layout_part=str(layout.part.partname),
                     master_part=str(layout.slide_master.part.partname),slots=actual,rendered_text=typography))
    if doc:doc.close()
    for key,v in stack.items():
        if len(v)>1:review.append('Cross-page alignment drift '+key)
    return dict(status='partial' if issues else 'ok',pages=pages,issues=issues,review=review,pictures=vision['pictures'],
                rendered_figures=proofs,alignment=stack,theme_by_master={str(m.part.partname):theme(m) for m in out.slide_masters},
                scope='Slide, master, slot and PDF text facts. Confirm crop, rasterized labels, footers and actual backgrounds visually.')
