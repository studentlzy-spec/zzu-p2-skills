"""Check sampled final colors and line visibility on actual exported pixels, in viewBox coordinates."""
from PIL import Image,ImageColor
from pathlib import Path
import math
import bindings

def sample(png,svg,s,wire,issues):
    begin=len(issues)
    root=bindings.parse(svg)
    index={e.get('id'):e for e in root.iter() if e.get('id')}
    if s.get('source_svg') and not s.get('check_pixels'):
        return dict(status='not_run',scope='Foreign drawing. Compare actual rendering against original; automated sampling requires this renderer geometry.')
    with Image.open(png) as im:
        canvas=im.convert('RGB')
    vx,vy,vw,vh=map(float,root.get('viewBox').split())
    sx=canvas.width/vw;sy=canvas.height/vh
    if abs(sx-sy)>max(sx,sy)*.02:issues.append('PNG scaling differs by axis')
    def seen(x,y,color,r=1):
        rgb=ImageColor.getrgb(color)[:3]
        x,y=round((x-vx)*sx),round((y-vy)*sy)
        return any(max(abs(c-v) for c,v in zip(canvas.getpixel((i,j)),rgb))<=24
                   for i in range(max(0,x-r),min(canvas.width,x+r+1))
                   for j in range(max(0,y-r),min(canvas.height,y+r+1)))
    nodes={};edges={}
    for key,(x,y,w,h) in wire['boxes'].items():
        el=index['box-'+key]
        color=el.get('fill')
        hits=sum(seen(x+w*fx,y+h*fy,color,2) for fx in (.22,.38,.62,.78) for fy in (.12,.88))
        nodes[key]=dict(hits=hits,checked=8,expected=color)
        if hits<2:issues.append('PNG fill missing or occluded '+key)
    for e in s.get('edges',[]):
        key=e['id'];path=wire['routes'][key]
        line=index['edge-'+key+'-wire']
        stroke=line.get('stroke')
        scores=[];gap_counts=[]
        for (x,y),(u,v) in zip(path,path[1:]):
            span=math.hypot(u-x,v-y)
            if span<6:continue
            n=max(8,min(131,int(span/2)))
            hits=sum(seen(x+(u-x)*(j+.5)/n,y+(v-y)*(j+.5)/n,stroke,1) for j in range(n))
            scores.append(round(hits/n,3))
            if line.get('stroke-dasharray') and span>=70 and min(sx,sy)>=1:
                # Sample the center of each rendered pixel column away from terminal decoration.
                m=max(40,int((span-32)*min(sx,sy)))
                misses=0
                for j in range(m):
                    r=(6+(span-32)*(j+.5)/m)/span
                    if not seen(x+(u-x)*r,y+(v-y)*r,stroke,0):misses+=1
                gap_counts.append(dict(sample_count=m,background=misses))
                if misses/m<.09:issues.append('PNG dash gaps lost '+key)
            limit=.27 if line.get('stroke-dasharray') else .82
            if hits/n<limit:issues.append('PNG wire hidden or wrong stroke '+key)
        edges[key]={'coverage':scores,'ink':stroke,'gap_counts':gap_counts}
    return dict(status='failed' if len(issues)>begin else ('passed' if nodes or edges else 'not_run'),nodes=nodes,edges=edges,scope='Sparse expected-color neighborhoods. Confirm every glyph, route and occlusion visually.')
