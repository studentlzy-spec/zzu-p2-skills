"""Build only the two synthetic input files for a ratio-change illustration."""
from pathlib import Path
import sys,shutil,json
from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE,XL_LABEL_POSITION
from pptx.dml.color import RGBColor
from pptx.oxml.ns import qn
from lxml import etree as ET

def target(path):
    p=Presentation()
    p.slide_width=Inches(13+1/3);p.slide_height=Inches(7.5)
    for layout_id in (0,1,3):
        layout=p.slide_layouts[layout_id]
        layout.name={0:'Seminar opening',1:'Seminar argument',3:'Seminar evidence'}[layout_id]
        for ph in layout.placeholders:
            k=ph.placeholder_format.idx
            pos={0:(.72,.37,11.9,1.08),1:(.82,1.82,11.66,4.6),
                 10:(.75,6.94,2,.34),11:(3.06,6.94,7.2,.34),12:(11.39,6.94,1.18,.34)}.get(k)
            if layout_id==0 and k in (0,1):
                pos=[(.9,2.03,11.55,1.32),(1.05,3.68,11.2,1.08)][k]
            if layout_id==3 and k in (1,2):
                pos=(.79,1.9,4.78,4.56) if k==1 else (5.99,1.75,6.6,4.76)
            if pos:ph.left,ph.top,ph.width,ph.height=map(Inches,pos)
    # Native layout decoration on all three target page types.
    for i in (0,1,3):
        root=p.slide_layouts[i]._element.find('.//'+qn('p:spTree'))
        for idx,box,color in [(91,(0,0,13+1/3,.09),'147367'),(92,(.72,6.80,11.87,.016),'9DBAB8')]:
            x,y,w,h=map(Inches,box)
            node=ET.fromstring(('<p:sp xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
                f'<p:nvSpPr><p:cNvPr id="{idx}" name="Layout rule {idx}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
                f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
                f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill><a:ln><a:noFill/></a:ln></p:spPr></p:sp>').encode())
            root.append(node)
    p.save(path)

def original(path,spec):
    p=Presentation()
    for n,row in enumerate(spec['slides'],1):
        slide=p.slides.add_slide(p.slide_layouts[row['layout']])
        slide.shapes.title.text=row.get('old_title',row['title'])
        slide.placeholders[1].text='\n'.join(row['body'])
        if row.get('source_chart_id'):
            data=CategoryChartData();data.categories=['Base','Index']
            data.add_series('min',[12,9])
            obj=slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(5.25), Inches(2), Inches(4.15), Inches(3.72),data)
            if obj.shape_id!=row['source_chart_id']:raise ValueError('inspect the synthetic source chart id')
            chart=obj.chart;chart.has_legend=False
            chart.value_axis.minimum_scale=0;chart.value_axis.maximum_scale=16;chart.value_axis.has_major_gridlines=False
            chart.plots[0].has_data_labels=True
            chart.plots[0].data_labels.position=XL_LABEL_POSITION.OUTSIDE_END
            chart.plots[0].data_labels.number_format='0" min"'
            for pt,color in zip(chart.series[0].points,['324D69','147367']):
                pt.format.fill.solid();pt.format.fill.fore_color.rgb=RGBColor.from_string(color)
        slide.notes_slide.notes_text_frame.text=row['notes']
    p.save(path)

def create(out):
    out.mkdir(exist_ok=False,parents=True)
    root=Path(__file__).parent
    for name in ('plan.json','case.json','source.txt','order.json'):shutil.copyfile(root/name,out/name)
    target(out/'template.pptx')
    original(out/'source.pptx',json.loads((root/'plan.json').read_text(encoding='utf8')))
    print('Synthetic inputs only. Source 4:3 to target 16:9.')
if __name__=='__main__':create(Path(sys.argv[1]))
