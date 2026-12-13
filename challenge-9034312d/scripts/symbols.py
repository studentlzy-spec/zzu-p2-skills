"""Small editable pictograms. These are schematic symbols, never scale drawings."""
from xml.etree import ElementTree as E

def draw(node,kind,x,y,key):
    g=E.SubElement(node,'g',{'id':'icon-'+key,'data-symbol':kind,'stroke':'#20546a','stroke-width':'2.1',
                           'fill':'none','stroke-linecap':'round','stroke-linejoin':'round'})
    def add(tag,**kw):
        E.SubElement(g,tag,{k:str(v) for k,v in kw.items()})
    def wire(*pts):
        add('polyline',points=' '.join('%g,%g'%(x+i,y+j) for i,j in pts))
    if kind=='display':
        add('rect',x=x-16,y=y-13,width=32,height=22,rx=3)
        wire((0,9),(0,14));wire((-9,14),(9,14))
    elif kind=='sensor':
        add('circle',cx=x,cy=y,r=14)
        wire((-8,4),(-3,4),(0,-7),(4,4),(8,4))
    elif kind=='junction':
        wire((-16,0),(0,0),(0,-10),(15,-10));wire((0,0),(0,10),(15,10))
        add('circle',cx=x,cy=y,r=3,fill='#20546a')
    elif kind=='document':
        wire((-12,15),(-12,-15),(5,-15),(12,-8),(12,15),(-12,15))
        wire((4,-15),(4,-7),(12,-7))
        for h in (-1,5,10):wire((-6,h),(6,h))
    elif kind=='storage':
        add('ellipse',cx=x,cy=y-10,rx=14,ry=5)
        for z in (0,10):
            add('path',d='M%g %g q14 9 28 0'%(x-14,y+z))
        for z in (-14,14):wire((z,-10),(z,10))
    elif kind=='stage':
        wire((-12,15),(-12,-15),(11,-11),(4,-4),(11,2),(-12,-1))
    elif kind=='lens':
        add('path',d='M%g %g q16 16 0 32 q-16 -16 0 -32Z'%(x,y-16))
        wire((-17,0),(17,0))
    else:raise ValueError('Unknown symbol '+str(kind))
