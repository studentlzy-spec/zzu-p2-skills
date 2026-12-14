"""Fit the visible part of an existing raster into a new slide slot without resampling."""
from io import BytesIO
from hashlib import sha256
from math import radians, sin, cos, isfinite
from pptx.oxml.ns import qn
from PIL import Image

SIDES=('left','right','top','bottom')
def frame(shape):
    xfrm=shape._element.find('./'+qn('p:spPr')+'/'+qn('a:xfrm'))
    flip=[xfrm.get(k,'0') in ('true','1') if xfrm is not None else False for k in ('flipH','flipV')]
    return dict(crop=[round(float(getattr(shape,'crop_'+k)),6) for k in SIDES],
                rotation=round(float(shape.rotation)%360,6),flip=flip)

def migrate(slide,original,box):
    blob=original.image.blob
    meta=frame(original)
    l,r,t,b=meta['crop']
    if not all(map(isfinite,(l,r,t,b))) or min(l,r,t,b)<0 or max(l+r,t+b)>=1:
        raise ValueError('Invalid crop or out-of-frame padding. Inspect the source panel.')
    if original._element.find('.//'+qn('a:tile')) is not None:
        raise ValueError('Tiled picture cannot be treated as a single panel')
    geom=original._element.find('.//'+qn('a:prstGeom'))
    if geom is not None and geom.get('prst')!='rect':
        raise ValueError('Non-rectangular picture mask needs a native shape edit')
    with Image.open(BytesIO(blob)) as im:
        if im.getexif().get(274,1)!=1:raise ValueError('Review image orientation before moving this panel')
        iw,ih=im.size
    x,y,w,h=map(int,box)
    vw,vh=iw*(1-l-r),ih*(1-t-b)
    theta=radians(meta['rotation'])
    c,s=abs(cos(theta)),abs(sin(theta))
    scale=min(w/(vw*c+vh*s),h/(vh*c+vw*s))
    fw,fh=int(vw*scale),int(vh*scale)
    if min(fw,fh)<=0:raise ValueError('Insufficient space for this crop')
    obj=slide.shapes.add_picture(BytesIO(blob),int(x+(w-fw)/2),int(y+(h-fh)/2),fw,fh)
    for k,v in zip(SIDES,meta['crop']):setattr(obj,'crop_'+k,v)
    obj.rotation=meta['rotation']
    for k,flip in zip(('flipH','flipV'),meta['flip']):
        if flip:obj._element.spPr.xfrm.set(k,'1')
    old=original._element.find('.//'+qn('p:cNvPr'))
    new=obj._element.find('.//'+qn('p:cNvPr'))
    if old is not None and new is not None:
        for k in ('descr','title'):
            if old.get(k):new.set(k,old.get(k))
    if frame(obj)!=meta or obj.image.blob!=blob:raise ValueError('Image or view has changed')
    return obj,dict(source_picture_id=original.shape_id,sha256=sha256(blob).hexdigest(),
                    frame=meta,visible_pixels=[round(vw,2),round(vh,2)],
                    bounds_after_rotation=[round(fw*c+fh*s),round(fw*s+fh*c)],slot=list(box))
