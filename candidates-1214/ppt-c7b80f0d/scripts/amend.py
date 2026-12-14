"""Surgical changes to a real starting deck. Non-target OPC parts remain byte-identical."""
from zipfile import ZipFile
from hashlib import sha256
from pptx import Presentation
from pptx.oxml.ns import qn
from lxml import etree as ET
import re

def digest(data):
    return sha256(data).hexdigest()

def fragments(shape):
    """Yield sequences of adjacent text runs. Fields and manual breaks are boundaries."""
    for para in shape.iter(qn("a:p")):
        segment=[]
        for child in para:
            t=child.find(qn("a:t"))
            if child.tag==qn("a:r") and t is not None and not any(n.tag in
               (qn("a:hlinkClick"),qn("a:hlinkMouseOver")) for n in child.iter()):
                segment.append(t)
            elif segment:
                yield segment
                segment=[]
        if segment:yield segment

def patch(obj,op):
    before,after=op['before'],op['after']
    if not before or before==after or any(x in before+after for x in '\r\n\v'):
        raise ValueError('Choose a nonempty original and a different single-line replacement')
    hits=[]
    for segment in fragments(obj):
        text=''.join(x.text or '' for x in segment)
        for m in re.finditer('(?='+re.escape(before)+')',text):
            hits.append((segment,m.start()))
    if len(hits)!=1:raise ValueError(f"Expected one text match on shape {op['shape_id']}, found {len(hits)}")
    seg,begin=hits[0]
    end=begin+len(before)
    offset=0
    for x in seg:
        s=x.text or ''
        stop=offset+len(s)
        if offset<end and stop>begin:
            x.text=s[:max(0,begin-offset)]+(after if offset<=begin<stop else '')+s[max(0,end-offset):]
            if x.text and x.text.strip()!=x.text:
                x.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
        offset=stop

def apply(source,template,out,p):
    if not source:raise ValueError('Edit mode requires --original')
    if out.resolve() in (source.resolve(),template.resolve()):raise ValueError('Protect the source files')
    deck=Presentation(source)
    ref=Presentation(template)
    if len(deck.slides)!=len(p['pages']):raise ValueError('For a change in page count, use a separate adaptation plan')
    updates={};changes=[];pages=[]
    with ZipFile(source) as z:
        names=z.namelist()
        if len(names)!=len(set(names)):raise ValueError('Duplicate PPTX archive entry')
        if any(s.startswith('_xmlsignatures/') for s in names):raise ValueError('Signed presentations need explicit re-signing')
        for i,(slide,page) in enumerate(zip(deck.slides,p['pages']),1):
            mi,li=page.get('master_index',0),page['layout_index']
            if type(mi)!=int or type(li)!=int or min(mi,li)<0:raise ValueError('Invalid template index')
            layout=ref.slide_masters[mi].slide_layouts[li]
            for a,b in [(layout,slide.slide_layout),(layout.slide_master,slide.slide_layout.slide_master)]:
                if a.part.partname!=b.part.partname or a.part.blob!=b.part.blob:
                    raise ValueError(f'Page {i} uses a different template. Map it explicitly before editing')
            def theme(m):
                return sorted(digest(r.target_part.blob) for r in m.part.rels.values() if r.reltype.endswith('/theme') and not r.is_external)
            if theme(slide.slide_layout.slide_master)!=theme(layout.slide_master):
                raise ValueError(f'Page {i} theme mismatch')
            slots={k:page[k+'_idx'] for k in ('title','subtitle','body','figure') if k+'_idx' in page}
            if len(slots)!=len(set(slots.values())):raise ValueError('Duplicate slot')
            if 'figure' in slots and not page.get('picture'):slots.pop('figure')
            pages.append(dict(slide=i,master_index=mi,layout_index=li,layout=layout.name,slots=slots))
            for op in page.get('edits',[]):
                if not op.get('reason'):raise ValueError('Record the work order reason for each change')
                where=op.get('part','slide')
                if where not in ('slide','notes') or (where=='notes' and not slide.has_notes_slide):
                    raise ValueError('Select an existing slide or notes object')
                obj=slide if where=='slide' else slide.notes_slide
                name=str(obj.part.partname).lstrip('/')
                if name not in updates:
                    updates[name]=ET.fromstring(z.read(name),ET.XMLParser(resolve_entities=False,no_network=True))
                matches=[s for s in updates[name].iter(qn('p:sp')) if
                         any(n.get('id')==str(op['shape_id']) for n in s.iter(qn('p:cNvPr')))]
                if len(matches)!=1:raise ValueError(f'Page {i}: shape ID missing or ambiguous')
                patch(matches[0],op)
                changes.append(dict(page=i,part=name,shape_id=op['shape_id'],before=op['before'],after=op['after'],reason=op['reason']))
        if not updates:raise ValueError('No precise text edits specified')
        with ZipFile(out,'x') as dest:
            for item in z.infolist():
                name=item.filename
                data=ET.tostring(updates[name],encoding='UTF-8',xml_declaration=True,standalone=True) if name in updates else z.read(name)
                dest.writestr(item,data)
    result=compare(source,out,updates)
    return dict(pages=pages,warnings=[],edits=changes,original_parts=result)

def compare(source,out,changed):
    with ZipFile(source) as left, ZipFile(out) as right:
        if left.namelist()!=right.namelist():raise ValueError('Archive entries differ')
        actual=[n for n in left.namelist() if digest(left.read(n))!=digest(right.read(n))]
        if set(actual)!=set(changed):raise ValueError('Unexpected PPTX part differences '+str(actual))
        return dict(changed=actual,protected=len(left.namelist())-len(actual))
