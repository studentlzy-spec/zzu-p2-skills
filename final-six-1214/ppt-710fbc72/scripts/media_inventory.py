"""List page-local image/chart selectors. Reading a source must not follow external links."""
import argparse, json
from pathlib import Path
from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.enum.shapes import MSO_SHAPE_TYPE as T
from pptx.opc.constants import RELATIONSHIP_TYPE as RT

def inventory(src):
    for n,slide in enumerate(Presentation(str(src)).slides,1):
        title=slide.shapes.title
        page=dict(source_slide=n,heading=title.text if title is not None else "",objects=[])
        for s in slide.shapes:
            item=dict(id=s.shape_id,name=s.name,selector=None)
            try:
                if s.has_chart:
                    part=s.chart.part
                    rels=list(part.rels.values())
                    item.update(kind="chart",series=[v.name for v in s.chart.series])
                    if len(rels)==1 and not rels[0].is_external and rels[0].reltype==RT.PACKAGE and str(rels[0].target_part.partname).lower().endswith(".xlsx"):
                        item["selector"]=dict(source_slide=n,source_chart_id=s.shape_id)
                    else:item["review"]="Linked, missing or compound chart data"
                elif s.shape_type==T.PICTURE:
                    crop={k:float(getattr(s,'crop_'+k)) for k in ('left','right','top','bottom')}
                    item.update(kind="picture",pixels=s.image.size,crop=crop,rotation=s.rotation)
                    geom=s._element.find('.//'+qn('a:prstGeom'))
                    if (min(crop.values())<0 or crop['left']+crop['right']>=1 or crop['top']+crop['bottom']>=1
                        or s._element.find('.//'+qn('a:tile')) is not None or (geom is not None and geom.get("prst")!='rect')):
                        item["review"]="Check source crop or nonrectangular shape"
                    elif Path(__file__).with_name("panel.py").is_file():
                        item["selector"]=dict(source_slide=n,source_picture_id=s.shape_id)
                    else:item["review"]="Use a verified figure file or retain the source slide"
                elif s.shape_type==T.GROUP:
                    item.update(kind="group",review="Inspect components and preserve the original group")
                else:continue
            except Exception as e:item["review"]=str(e)
            page["objects"].append(item)
        yield page

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    a=parser.parse_args()
    print(json.dumps(list(inventory(a.source)),ensure_ascii=False,indent=2))
