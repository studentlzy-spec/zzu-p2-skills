"""Run a local regression example with synthetic files only. No platform inputs."""
import sys, json, subprocess, hashlib, tempfile
from pathlib import Path
from xml.etree import ElementTree as E
from pptx import Presentation
from PIL import Image, ImageDraw
from pptx.util import Inches

src=Path(__file__).resolve().parents[1]
def get(p):return json.loads(p.read_text(encoding="utf8"))
def put(p,v):
    p.write_text(json.dumps(v,ensure_ascii=False),encoding="utf8")
    return p
def invoke(script,*args,code=None):
    cp=subprocess.run([sys.executable,'-B','-X','utf8',str(src/'scripts'/(script+'.py')),*map(str,args)],capture_output=True,encoding='utf-8',timeout=55)
    if code is not None: assert cp.returncode==code,(script,cp.stdout[-450:],cp.stderr[-400:])
    elif cp.returncode not in (0,1):raise Exception(cp.stderr[-500:])
    return cp

def verify(t):
    out=t/"out"
    src_ppt=Presentation()
    slide=src_ppt.slides.add_slide(src_ppt.slide_layouts[1])
    slide.shapes.title.text="Two intervals"
    slide.placeholders[1].text="8 to 6 min"
    source_img=t/'sample.png'
    img=Image.new("RGB",(320,200),"white")
    draw=ImageDraw.Draw(img)
    draw.rectangle((30,35,270,85),fill="#145b72")
    draw.rectangle((30,110,210,160),fill="#006f69")
    img.save(source_img)
    img=slide.shapes.add_picture(str(source_img),Inches(6),Inches(2),width=Inches(3))
    img.name="Observed times"
    src_ppt.save(t/'start.pptx')
    src_ppt.slide_layouts[1].name='Workshop Layout'
    src_ppt.save(t/'theme.pptx')
    plan=dict(mode='adapt',count=1,seconds=30,template='theme.pptx',source='start.pptx',slides=[dict(source_slide=1,layout=1,title='Two intervals',body=['8 to 6 min'],notes='Explain the paired records.',seconds=30,evidence=['p.1, chart'],source_picture_id=img.shape_id,caption='Fig. 1   Review times')])
    before=(t/'start.pptx').read_bytes()
    invoke('deck','build',put(t/'plan.json',plan),out,code=0)
    s=Presentation(out/'talk.pptx').slides[0]
    assert s.slide_layout.name=='Workshop Layout'
    assert before==(t/'start.pptx').read_bytes()
    pics=[sh for sh in s.shapes if sh.shape_type==13]
    assert len(pics)==1 and pics[0].image.blob==source_img.read_bytes(),"Original figure missing despite source_picture_id"
    invoke('compare',t/'plan.json',out,code=0)
    from zipfile import ZipFile
    swapped=t/'swapped'
    swapped.mkdir()
    from io import BytesIO
    raw=BytesIO()
    Image.new("RGB",(10,10),"red").save(raw,format="PNG")
    with ZipFile(out/'talk.pptx') as data, ZipFile(swapped/'talk.pptx','w') as corrupted:
        for name in data.namelist():
            corrupted.writestr(name,raw.getvalue() if name.startswith("ppt/media/") else data.read(name))
    invoke('compare',t/'plan.json',swapped,code=1)
    assert any("original picture" in v for v in get(swapped/'comparison.json')['issues'])
    plan['slides'][0]['source_picture_id']=404
    invoke('deck','build',put(t/'invalid.json',plan),t/'bad',code=1)
if __name__=="__main__":
    if not __debug__:raise RuntimeError("Run without optimization to enable checks")
    with tempfile.TemporaryDirectory() as folder:
        verify(Path(folder))
    print("PASS")
