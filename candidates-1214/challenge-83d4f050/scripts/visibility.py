"""Post-compositing checks for this kit's own wires. Never infer biology from colour."""
from xml.etree import ElementTree as ET
import math,re
from figure import STYLE

def probes(svg):
    root=ET.parse(svg).getroot()
    _,_,w,h=map(float,root.get("viewBox").split())
    rows=[]
    # Probe both flanks away from the shaft. Covering one side changes the symbol.
    anchors={'arrow':(-8,2.2),'openarrow':(-8,3.2),'diamond':(-6,2.3),
             'inhibit':(-5,6),'circle':(-4,3.3)}
    for group in root.iter():
        if group.get('class')!='edge-group':continue
        key=group.get('data-edge')
        path=next(e for e in group if e.get('id')=='edge-'+key)
        rel=path.get('class').split('rel-')[-1]
        kind,ink,_=STYLE[rel]
        rgb=tuple(bytes.fromhex(ink[1:]))
        coords=[]
        for part in path.get('d').split('M')[1:]:
            pts=[float(n) for n in re.findall(r'-?[\d.]+(?:e[-+]?\d+)?',part)]
            pts=list(zip(pts[::2],pts[1::2]))
            for (x,y),(X,Y) in zip(pts,pts[1:]):
                n=max(1,math.ceil(math.hypot(x-X,y-Y)/6))
                coords.extend((x+(X-x)*(i+.5)/n,y+(Y-y)*(i+.5)/n) for i in range(n))
        rows.append((key,'shaft',rgb,coords))
        for index,tip in enumerate(t for t in group if t.get('class')=='edge-terminal'):
            x,y,angle=map(float,re.findall(r'-?[\d.]+',tip.get('transform')))
            c,s=math.cos(math.radians(angle)),math.sin(math.radians(angle))
            u,v=anchors[kind]
            rows.append((key,'terminal-'+str(index+1),rgb,
                         [(x+c*u-s*b,y+s*u+c*b) for b in (v,-v)]))
    return w,h,rows

def sample(svg,png,pdf):
    import fitz
    from PIL import Image
    w,h,rows=probes(svg)
    report={'issues':[],'checks':[]}
    def inspect(img,fmt):
        sx,sy=img.width/w,img.height/h
        def hit(pt,ink):
            x,y=int(pt[0]*sx),int(pt[1]*sy)
            r=max(1,round(min(sx,sy)*.85))
            for a in range(max(0,x-r),min(img.width,x+r+1)):
                for b in range(max(0,y-r),min(img.height,y+r+1)):
                    if max(abs(v-t) for v,t in zip(img.getpixel((a,b)),ink))<62:
                        return True
            return False
        for key,part,color,points in rows:
            missing=[(round(x,1),round(y,1)) for x,y in points if not hit((x,y),color)]
            needed=part!='shaft' or len(missing)>max(1,len(points)*.14)
            report['checks'].append(dict(edge=key,part=part,format=fmt,probes=len(points),
                                         misses=len(missing),locations=missing[:6]))
            if not points or (missing and (needed or len(missing)==len(points))):
                report['issues'].append(f'{fmt}: check {key} {part} for occlusion at {missing[:2]}')
    with Image.open(png) as image:
        inspect(image.convert('RGB'),'png')
    with fitz.open(pdf) as doc:
        if len(doc)!=1:raise ValueError('expected single page')
        page=doc[0]
        scale=min(3*w/page.rect.width,3800/max(page.rect.width,page.rect.height))
        pix=page.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csRGB,alpha=False)
        inspect(Image.frombytes('RGB',(pix.width,pix.height),pix.samples),'pdf')
    return report
