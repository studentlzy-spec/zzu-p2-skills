"""One-page editable summary. Geometry and narrative are driven by the supplied material."""
from xml.etree import ElementTree as ET
import re,math
from decimal import Decimal
import fitz

INK='#132F46'
MUTED='#445F71'
TEAL='#006958'
PAPER='#FFFFFF'
NS='http://www.w3.org/2000/svg'

def fmt(float_value):
    return f'{float_value:.4f}'.rstrip('0').rstrip('.')

def width(s,size,bold=False):
    f='hebo' if bold else 'helv'
    return size*sum((fitz.get_text_length(c,fontname=f,fontsize=1) if ord(c)<256 else 1.06) for c in s)

def layout(s,out,issues):
    root=ET.Element('svg',{'xmlns':NS,'width':'1280','height':'720','viewBox':'0 0 1280 720'})
    if s.get('width_mm'):
        mm=float(s['width_mm'])
        if not 0<mm<=1000:raise ValueError('supply physical width in millimeters')
        root.set('width',fmt(mm)+'mm');root.set('height',fmt(mm*9/16)+'mm')
    anchors=s['refs']
    zh=s.get('language')=='zh'
    font=s.get('font') or ('Noto Sans CJK SC' if zh else 'Helvetica')
    label=lambda a,b:b if zh else a
    refs=[];boxes=[];scale={};entities=[]
    ET.SubElement(root,'title').text=s['question']
    ET.SubElement(root,'desc').text=s['method']+' '+s['claim']+' '+s['boundary']
    def el(g,tag,**kw):return ET.SubElement(g,tag,{k.replace('_','-'):str(v) for k,v in kw.items()})
    def bind(key,ref,**kw):
        if not ref:issues.append('Missing source '+key)
        refs.append(dict(id=key,ref=ref,**kw))
    def layer(k,ref):
        node=el(root,'g',id=k,data_ref=ref)
        bind(k,ref,attrs={'data-ref':ref})
        return node
    def rect(g,x,y,w,h,fill,**kw):
        return el(g,'rect',x=x,y=y,width=w,height=h,fill=fill,**kw)
    def text(g,k,x,y,copy,size,space,color=INK,bold=False,anchor='start',ref=None):
        copy=str(copy)
        if not copy.strip():issues.append('empty label '+k)
        while size>18 and width(copy,size,bold)>space*.98:size-=1
        w=width(copy,size,bold)
        if w>space:issues.append(k+': shorten copy or expand its bounds')
        left={'middle':x-w/2,'end':x-w}.get(anchor,x)
        box=[left,y-size,left+w,y+size*.24]
        if left<0 or left+w>1281 or box[1]<0 or box[3]>720:issues.append('outside canvas '+k)
        for old,b in boxes:
            if min(box[2],b[2])-max(box[0],b[0])>2 and min(box[3],b[3])-max(box[1],b[1])>3:
                issues.append('review label collision '+old+' / '+k)
        boxes.append((k,box))
        node=el(g,'text',id=k,x=x,y=y,font_size=size,font_family=font,text_anchor=anchor,fill=color,
                font_weight='700' if bold else '400')
        node.text=copy
        bind(k,ref or g.get('data-ref'),text=copy,parent=g.get('id'))
    def two(g,k,x,y,v,pt,space,ref):
        if width(v,pt,True)<space:text(g,k,x,y,v,pt,space,bold=True,ref=ref);return
        pieces=re.findall(r'[A-Za-z0-9.,%/+_-]+|\s+|.',v)
        sep=min(range(1,len(pieces)),key=lambda j:abs(width(''.join(pieces[:j]),1)-width(''.join(pieces[j:]),1)),default=None)
        if not sep:text(g,k,x,y,v,pt,space,bold=True,ref=ref);return
        for n,line in enumerate((''.join(pieces[:sep]).strip(),''.join(pieces[sep:]).strip())):
            text(g,k+'-'+str(n+1),x,y-13+30*n,line,pt,space,bold=True,ref=ref)
    rect(root,0,0,1280,720,PAPER,id='paper')
    q=layer('panel-question',anchors['question'])
    text(q,'topic',54,45,s.get('topic') or label('RESEARCH QUESTION','研究问题'),20,1150,TEAL,True)
    text(q,'question',52,106,s['question'],46,1170,INK,True)
    rect(q,52,134,1176,2,'#B7CBCF')
    g=layer('panel-method',anchors['method'])
    text(g,'steps-title',54,185,label('01   METHOD','01   研究方法'),21,390,TEAL,True)
    two(g,'method',54,241,s['method'],26,370,anchors['method'])
    steps=s.get('steps',[])
    if not 1<=len(steps)<=3:raise ValueError('use one to three sourced steps, combine related actions')
    if len(steps)>1:rect(g,72,318,2,(len(steps)-1)*82,'#A6C1C2')
    for i,st in enumerate(steps):
        y=318+82*i;key='method-'+str(i+1)
        el(g,'circle',id=key+'-point',cx=73,cy=y,r=18,fill='#E3F3EF')
        text(g,key+'-index',73,y+7,i+1,19,28,TEAL,True,'middle',st['ref'])
        two(g,key,108,y+7,st['label'],21,315,st['ref'])
    rect(root,452,164,2,369,'#D2E1E2')
    z=layer('panel-result',anchors['result'])
    text(z,'results-title',496,185,label('02   RESULT','02   核心结果'),21,315,TEAL,True)
    text(z,'conditions',1224,185,s['conditions'],21,415,MUTED,False,'end')
    text(z,'measure',496,242,s['measure'],30,726,INK,True)
    rows=s.get('series',[])
    if rows:
        if not 1<=len(rows)<=4:raise ValueError('choose up to four directly comparable groups')
        vs=[Decimal(str(r['value'])) for r in rows]
        if not all(v.is_finite() and v>=0 for v in vs) or max(vs)==0:raise ValueError('Use a signed or qualitative layout, not a truncated bar')
        if len({r.get('unit') for r in rows})!=1 or not rows[0]['unit']:raise ValueError('one common unit is required')
        high=Decimal(str(s.get('scale_max',max(vs))))
        if not high.is_finite() or high<max(vs):raise ValueError('scale would suppress observations')
        scale=dict(minimum='0',maximum=str(high),unit=rows[0]['unit'],x0=673,span=392,items=[])
        rect(z,672,273,2,215,'#95B3BC',id='origin')
        gap=214/len(rows)
        ids=set()
        for i,(r,v) in enumerate(zip(rows,vs)):
            ref=r['ref'];k=r['id']
            if k in ids or not re.fullmatch('[a-zA-Z0-9_-]+',k):raise ValueError('invalid or duplicate series id')
            ids.add(k)
            y=round(272+gap*(i+.5))
            color=r.get('color',('#2B5370','#007D69','#A24620','#6C518B')[i])
            if not re.fullmatch('#[0-9A-Fa-f]{6}',color):raise ValueError('use hex colors')
            w=fmt(float(v/high)*392)
            key='bar-'+k
            text(z,'label-'+k,644,y+8,r['label'],23,148,INK,True,'end',ref)
            rect(z,651,y-5,10,10,color,id='legend-'+k)
            bind('legend-'+k,ref,attrs={'fill':color})
            rect(z,673,y-14,w,28,color,id=key,data_value=r['value'],data_unit=r['unit'])
            bind(key,ref,parent='panel-result',legend_id='legend-'+k,attrs={'x':'673','y':str(y-14),'width':w,'data-value':str(r['value']),'data-unit':r['unit']})
            text(z,'readout-'+k,1224,y+9,str(r['value'])+' '+r['unit'],25,142,INK,True,'end',ref)
            scale['items'].append(dict(id=key,value=str(v),ref=ref))
        text(z,'zero',673,519,'0',18,85,MUTED,False,'middle')
        text(z,'maximum',1065,519,str(high)+' '+rows[0]['unit'],18,235,MUTED,False,'end')
    else:
        relations=s.get('relations',[])
        if not 1<=len(relations)<=3:raise ValueError('supply source values or one to three independent relations')
        for i,r in enumerate(relations):
            a,b,ref=r['from'],r['to'],r['ref']
            key='link-'+str(i+1)
            y=303+86*i
            for x,side,entity in [(496,'left',a),(1010,'right',b)]:
                rect(z,x,y-30,215,61,'#E3F3EF' if side=='left' else '#EBF1F7',rx=6)
                text(z,key+'-'+side,x+107,y+8,entity,22,198,INK,True,'middle',ref)
            kind=r['kind']
            tips={'directed':'M992 0 L978 -7 L978 7 Z','inhibit':'M988 -10 L988 10','association':''}
            if kind not in tips:raise ValueError('Classify the link using the actual source')
            d='M725 0 H988 '+tips[kind]
            el(z,'path',id=key,transform=f'translate(0 {y+10})',d=d,stroke=TEAL,stroke_width=3,fill=TEAL)
            bind(key,ref,parent='panel-result',attrs=dict(d=d,transform=f'translate(0 {y+10})'))
            text(z,key+'-verb',856,y-7,r['label'],21,252,TEAL,True,'middle',ref)
            entities.append(dict(r,id=key))
    a=layer('panel-claim',anchors['claim'])
    rect(a,0,558,1280,162,INK)
    text(a,'claim',54,624,s['claim'],35,1166,PAPER,True)
    text(a,'boundary',54,676,s['boundary'],23,1166,'#D6E9F0',ref=anchors['boundary'])
    ET.ElementTree(root).write(out,encoding='utf-8',xml_declaration=True)
    return dict(bindings=refs,scale=scale,relations=entities,boxes=boxes,font=font,canvas=[1280,720])
