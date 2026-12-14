"""Tie workorder constraints and original files to the reopened PPTX, including untouched pages."""
from pathlib import Path
from hashlib import sha256
from copy import deepcopy
from decimal import Decimal
from io import BytesIO
from zipfile import ZipFile
from lxml import etree as ET
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.oxml.ns import qn
import json,re
import native

def digest(path):return sha256(Path(path).read_bytes()).hexdigest()
def normal(v):return ''.join(str(v).replace('\u00ad','').split())
def check_token(txt,token):
    return bool(re.search(r'(?<![\d.])'+re.escape(normal(token))+r'(?!\d)',normal(txt)))

def replace_chart(slide,sp,log,page):
    """One simple category series only. Never silently discard other series, extra sheets or formulas."""
    from openpyxl import load_workbook
    sid=sp['chart_id']
    obj,=[sh for sh in slide.shapes if sh.shape_id==sid and sh.has_chart]
    ch=obj.chart
    if len(ch.plots)!=1 or len(ch.series)!=1 or 'COLUMN_CLUSTERED' not in str(ch.chart_type):
        raise ValueError('use a dedicated editor for complex chart types')
    old=ch.series[0]
    expected=sp['chart_before']
    cats,values=native.unpack(expected)
    if (cats,values,expected['unit'])!=([c.label for c in ch.plots[0].categories],list(old.values),old.name):
        raise ValueError('starting chart differs from declared original')
    book=load_workbook(BytesIO(ch.part.chart_workbook.xlsx_part.blob),read_only=True,data_only=False)
    cells=list(book.active.values)
    safe=len(book.sheetnames)==1 and len(cells)==len(cats)+1 and len(cells[0])==2 and cells[0][1]==old.name and cells[1:]==list(zip(cats,values))
    book.close()
    if not safe:raise ValueError('source workbook has additional content or conflicts with cache')
    new=sp['chart']
    lab,val=native.unpack(new)
    if lab!=cats or new['unit']!=old.name:raise ValueError('preserve label order and units or use a dedicated chart migration')
    if val==values:raise ValueError('no change in chart')
    if ch.value_axis.maximum_scale is not None and max(val)>ch.value_axis.maximum_scale:
        raise ValueError('new axis range needs separate approval')
    data=CategoryChartData()
    data.categories=lab;data.add_series(new['unit'],val)
    ch.replace_data(data)
    log.append(dict(slide=page,shape_id=sid,kind='chart',before=values,after=val,unit=new['unit'],ref=new['ref']))

def pointer(obj,key):
    if not key.startswith('/'):raise ValueError('Use JSON pointer starting with /')
    for part in key[1:].split('/'):
        part=part.replace('~1','/').replace('~0','~')
        obj=obj[int(part)] if isinstance(obj,list) else obj[part]
    return obj

def order(p,case,issues):
    ref=p.get('workorder')
    if not ref:return {'scope':'No separate slide workorder supplied. Compare directly with case and task.'}
    file=Path(ref)
    raw=json.loads(file.read_text(encoding='utf-8-sig'))
    evidence=[]
    for field,spec in p.get('order_map',{}).items():
        if isinstance(spec,str):spec={'pointer':spec}
        try:
            observed=pointer(raw,spec['pointer'])
            if spec.get('factor') is not None:expected=Decimal(str(observed))*Decimal(str(spec['factor']))
            elif spec.get('mapping'):expected=spec['mapping'][str(observed)]
            else:expected=observed
            planned=p.get(field) if field!='case_id' else case.get('case_id')
            ok=expected==planned
            if not ok:issues.append('workorder differs from '+field)
            evidence.append(dict(field=field,pointer=spec['pointer'],raw=observed,planned=planned,match=ok))
        except (KeyError,IndexError,ValueError,TypeError) as exc:issues.append('check workorder path '+field+': '+str(exc))
    if not evidence:issues.append('map actual workorder keys in order_map')
    return dict(source=file.name,sha256=digest(file),mapped=evidence)

def material(slide,spec,n,issues):
    records=[]
    for a in spec.get('materials',[]):
        file=Path(a['file'])
        rec=dict(a);rec['sha256']=digest(file)
        if a.get('sha256') and a['sha256']!=rec['sha256']:issues.append('Page %s material version changed'%n)
        if not a.get('locator') or not a.get('basis'):issues.append('Page %s needs locator and justification'%n)
        if a.get('quote'):
            lines=file.read_text(encoding='utf-8-sig').splitlines()
            start=a.get('start',1);end=a.get('end',len(lines))
            if not 1<=start<=end<=len(lines) or normal(a['quote']) not in normal(' '.join(lines[start-1:end])):
                issues.append('Page %s quote missing at indicated location'%n)
            rec['lines']=[start,end]
        elif not a.get('observation'):issues.append('Page %s missing evidence or visual observation'%n)
        for v in a.get('values',[]):
            if not check_token(a.get('quote',''),str(v)):issues.append('Page %s value or unit absent in cited text: %s'%(n,v))
            if not check_token(slide,v) and str(v) not in spec.get('chart',{}).get('value_tokens',[]):
                issues.append('Page %s verify exact visible value: %s'%(n,v))
        records.append(rec)
    return records

def signature(xml):
    if not isinstance(xml.tag,str):return None
    return [xml.tag,sorted(xml.attrib.items()),xml.text if xml.text and (xml.text.strip() or xml.tag==qn('a:t')) else '',
            [signature(child) for child in xml if isinstance(child.tag,str)]]

def mark(xml):
    return sha256(json.dumps(signature(xml),ensure_ascii=False).encode('utf8')).hexdigest()

def parts(file):
    with ZipFile(file) as z:
        return {n:mark(ET.fromstring(z.read(n),ET.XMLParser(resolve_entities=False,no_network=True))) for n in z.namelist()
                if n.endswith('.xml') and n.startswith(('ppt/slideMasters/','ppt/slideLayouts/'))}

def audit_text(before,after,sp,no,issues):
    """Reconstruct only the allowed text delta. Also guard sibling runs and table cells."""
    def items(shapes):
        for shp in shapes:
            if hasattr(shp, 'shapes'):
                yield from items(shp.shapes)
            else:
                yield shp
    def read(sh):
        if sh.has_text_frame:
            return sh.text_frame.text
        return tuple(t.text or '' for t in sh._element.iter(qn('a:t')))
    orig=list(items(before.shapes))
    expected={sh.shape_id:read(sh) for sh in orig}
    observed={sh.shape_id:read(sh) for sh in items(after.shapes)}
    if len(expected)!=len(orig):
        issues.append(f'Page {no}: duplicate original shape IDs')
    for name,value in (sp.get('patch') or {}).items():
        found=[sh for sh in orig if sh.name==name and sh.has_text_frame]
        if len(found)!=1:
            issues.append(f'Page {no}: ambiguous text patch for {name}')
        else:
            expected[found[0].shape_id]=str(value)
    for op in (sp.get('replacements') or []):
        sid=op['shape_id']
        t=expected.get(sid)
        old=op['before']
        if not old or not isinstance(t,str) or t.find(old)<0 or t.find(old)!=t.rfind(old):
            issues.append(f'Page {no}: ambiguous replacement on shape {sid}')
            continue
        expected[sid]=t.replace(old,op['after'],1)
    wrong=sorted(k for k in expected.keys()|observed.keys() if expected.get(k)!=observed.get(k))
    if wrong:
        issues.append(f'Page {no}: unexpected text in shapes {wrong}')
    return dict(shapes=len(expected),mismatched=wrong)

def original_scope(before,after,sp,no,issues):
    def inventory(slide):
        rows={}
        for sh in slide.shapes:
            raw=deepcopy(sh._element)
            for t in raw.iter(qn('a:t')):
                t.text='';t.attrib.pop('{http://www.w3.org/XML/1998/namespace}space',None)
            rows[sh.shape_id]=mark(raw)
        return rows
    left,right=inventory(before),inventory(after)
    if list(left)!=list(right):issues.append(f'Page {no}: shape order or IDs changed')
    diff=[k for k in left if left[k]!=right.get(k)]
    if diff:issues.append(f'Page {no}: inspect formatting or geometry {diff}')
    if before.slide_id!=after.slide_id:issues.append(f'Page {no}: original slide ID changed')
    if not sp.get('notes') and (before.has_notes_slide!=after.has_notes_slide or
        before.has_notes_slide and mark(before.notes_slide._element)!=mark(after.notes_slide._element)):
        issues.append(f'Page {no}: note formatting or contents changed')
    a=mark(before._element);b=mark(after._element)
    if not sp.get('patch') and not sp.get('replacements') and a!=b:issues.append(f'Page {no}: unexpected slide markup changed')
    for sh in before.shapes:
        dest=next((t for t in after.shapes if t.shape_id==sh.shape_id),None)
        if sh.has_chart and sp.get('chart_id')!=sh.shape_id and dest is not None and dest.has_chart:
            def workbook(shape):
                data=shape.chart.part.chart_workbook.xlsx_part
                return sha256(data.blob).hexdigest() if data is not None else None
            if workbook(sh)!=workbook(dest):issues.append(f'Page {no}: protected chart data modified')
    return dict(text_delta=audit_text(before,after,sp,no,issues),before=a,after=b,changed_geometry_or_format=diff,shape_order=list(right),unchanged_xml=a==b)

def inspect(target,p,case,issues):
    import compare
    source=Presentation(p['source']) if p.get('source') else None
    final=Presentation(target)
    reference=p.get('source') if p['mode']=='edit' else p.get('template')
    log=dict(order=order(p,case,issues),mode=p['mode'],slide_count=len(final.slides),seconds=p.get('seconds'),pages=[])
    if reference:
        from parts import inventory,guard
        delta=inventory(reference,target)
        log['package_delta']=delta
        if p['mode']=='edit':
            allowed=set()
            for i,sp in enumerate(p['slides']):
                old=source.slides[i]
                if sp.get('replacements') or sp.get('patch'):allowed.add(str(old.part.partname).lstrip('/'))
                if sp.get('notes') and old.has_notes_slide:allowed.add(str(old.notes_slide.part.partname).lstrip('/'))
                if sp.get('chart_id') is not None and sp.get('chart'):
                    obj,=[v for v in old.shapes if v.shape_id==sp['chart_id'] and v.has_chart]
                    chart=obj.chart.part
                    allowed.add(str(chart.partname).lstrip('/'))
                    if chart.chart_workbook.xlsx_part is not None:
                        allowed.add(str(chart.chart_workbook.xlsx_part.partname).lstrip('/'))
            # Explicit exceptions need original work order evidence, not observations of the output.
            for item in p.get('part_exceptions',[]):
                if not item.get('ref') or not item.get('reason'):issues.append('Part exception needs a locator and justification')
                else:allowed.add(item['name'])
            log['allowed_parts']=sorted(allowed)
            try:guard(delta,allowed)
            except ValueError as exc:issues.append(str(exc))
        a=parts(reference);b=parts(target)
        log['template_parts']={k:v==b.get(k) for k,v in a.items()}
        if a!=b:issues.append('slide layout/master content changed')
    if p.get('template'):
        expected=Presentation(p['template'])
        log['target_theme_match']=compare.assets(expected)==compare.assets(final)
        if not log['target_theme_match']:issues.append('actual template theme differs from target')
    for no,(sp,slide) in enumerate(zip(p['slides'],final.slides),1):
        visible='\n'.join(sh.text for sh in slide.shapes if sh.has_text_frame)
        record=dict(page=no,seconds=sp.get('seconds'),role=sp.get('role'),source_slide=sp.get('source_slide'),
                    source_materials=material(visible,sp,no,issues),claim=sp.get('takeaway') or sp.get('title'),
                    why=sp.get('why'),limit=sp.get('limit'),reason=sp.get('change_reason'))
        if not record['source_materials'] and not sp.get('anchors') and not sp.get('source_slide'):
            issues.append(f'Page {no}: no original file locator')
        for key in ('role','claim','why','limit'):
            if not record.get(key):issues.append(f'Page {no}: missing {key}')
        if sp.get('caption') and normal(sp['caption']) not in normal(visible):issues.append(f'Page {no}: missing figure caption')
        if p['mode']=='edit':
            if sp.get('source_slide',no)!=no:issues.append('edit must keep page order')
            record['retention']=original_scope(source.slides[no-1],slide,sp,no,issues)
            if any(sp.get(k) for k in ('patch','replacements','chart','notes')) and not sp.get('change_reason'):
                issues.append(f'Page {no}: give change rationale')
        if p['mode']=='adapt':
            old=source.slides[sp['source_slide']-1]
            record['source_texts']=[s.text for s in old.shapes if s.has_text_frame and s.text]
            record['kept']=sp.get('keep',[])
            required='\n'.join(record['source_texts'])
            for key in record['kept']:
                if normal(key) not in normal(required) or normal(key) not in normal(visible):issues.append(f'Page {no}: missing retained phrase {key}')
            if not sp.get('change_reason'):issues.append(f'Page {no}: explain adaptation and omissions')
        log['pages'].append(record)
    log['chart_readback'],extra=native.check(target,p);issues.extend(extra)
    return log
