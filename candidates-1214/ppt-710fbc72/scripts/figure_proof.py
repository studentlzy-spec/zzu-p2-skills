"""Compare visible evidence in the PDF figure slot against the editable slide."""
from collections import Counter
from pptx.oxml.ns import qn
from pptx.enum.chart import XL_CHART_TYPE
import fitz

def normalized(s):
    return ''.join(str(s).split()).replace('−','-')

def visible_bars(page,rect,chart):
    """Read solid, separately coloured columns in their actual clipped PDF region."""
    if chart.chart_type!=XL_CHART_TYPE.COLUMN_CLUSTERED or len(chart.series)!=1:
        return None
    s=chart.series[0]
    values=list(s.values)
    if len(values)<2 or not all(v is not None and v>0 for v in values):return None
    colors={}
    for p in s._element.findall(qn('c:dPt')):
        i=p.find(qn('c:idx'))
        key=p.find('./'+qn('c:spPr')+'/'+qn('a:solidFill')+'/'+qn('a:srgbClr'))
        if key is not None and i is not None and len(key)==0:
            colors[int(i.get('val'))]=tuple(bytes.fromhex(key.get('val')))
    if set(colors)!=set(range(len(values))) or len(set(colors.values()))!=len(values):return None
    if any(max(abs(a-b) for a,b in zip(colors[i],colors[j]))<28 for i in colors for j in range(i)):return None
    # Geometry is comparable for an unbroken, linear column axis starting at zero.
    axis=chart._chartSpace.find('.//'+qn('c:valAx'))
    if axis is None:return None
    scaling=axis.find(qn('c:scaling'))
    if scaling is not None:
        lo=scaling.find(qn('c:min'))
        if (lo is not None and float(lo.get('val'))!=0) or scaling.find(qn('c:logBase')) is not None:
            return None
    pix=page.get_pixmap(clip=rect,matrix=fitz.Matrix(1.5,1.5),colorspace=fitz.csRGB,alpha=False)
    raw=pix.samples
    hits={i:(Counter(),Counter()) for i in colors}
    # Index only substantial painted areas. Ignore small legends and letter shapes.
    for y in range(pix.height):
        for x in range(pix.width):
            j=3*(y*pix.width+x)
            rgb=raw[j:j+3]
            if rgb==b'\xff\xff\xff':continue
            for i,(r,g,b) in colors.items():
                if abs(rgb[0]-r)<12 and abs(rgb[1]-g)<12 and abs(rgb[2]-b)<12:
                    hits[i][0][x]+=1
                    hits[i][1][y]+=1
                    break
    result=[]
    for i,v in enumerate(values):
        xc,yc=hits[i]
        xs=[x for x,n in xc.items() if n>=max(3,max(xc.values(),default=0)*.6)]
        ys=[y for y,n in yc.items() if n>=max(3,max(yc.values(),default=0)*.6)]
        result.append(dict(index=i,value=v,center_px=sum(xs)/len(xs) if xs else None,
                           height_px=len(ys),base_px=max(ys) if ys else None))
    return result

def inspect(page,sh,sp):
    issues=[];review=[]
    x,y,w,h=[float(t)/12700 for t in (sh.left,sh.top,sh.width,sh.height)]
    rect=fitz.Rect(x,y,x+w,y+h)&page.rect
    if rect.is_empty:return {},['Empty figure bounds'],[]
    preview=page.get_pixmap(clip=rect,matrix=fitz.Matrix(1,1),alpha=False)
    if preview.is_unicolor:issues.append('Empty figure in rendered PDF')
    local=normalized(page.get_text(clip=rect))
    for v in sp.get('must_render_figure',[]):
        if not normalized(v) or normalized(v) not in local:issues.append('Missing figure-local text '+str(v))
    result=dict(bounds_pt=list(rect),shape_id=sh.shape_id)
    if sh.has_chart:
        columns=visible_bars(page,rect,sh.chart)
        result['columns']=columns
        if columns is None:review.append('Compare chart geometry and axis limits manually')
        elif any(c['height_px']==0 for c in columns):
            issues.append('A source column has no matching visible fill in the PDF')
        else:
            scale=max(c['height_px'] for c in columns)/max(c['value'] for c in columns)
            if any(abs(c['height_px']-scale*c['value'])>max(3,.035*scale*c['value']) for c in columns):
                review.append('Column heights differ from a zero-baseline linear plot. Check axis limits and values')
            centers=[c['center_px'] for c in columns]
            if centers!=sorted(centers):review.append('Check category order and horizontal axis direction')
            bases=[c['base_px'] for c in columns]
            if max(bases)-min(bases)>3:review.append('Check unequal column baselines')
    return result,issues,review
