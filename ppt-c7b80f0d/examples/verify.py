"""Run a local regression example with synthetic files only. No platform inputs."""
import sys, json, subprocess, hashlib, tempfile
from pathlib import Path
from xml.etree import ElementTree as E
import fitz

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
    with fitz.open() as pdf:
        page=pdf.new_page(width=500,height=500)
        page.insert_text((40,50),'Figure 1. Review times in minutes')
        page.draw_rect((35,90,180,210),fill=(0,0.3,0.6))
        pdf.save(t/'source.pdf')
    row=dict(quote='Figure 1. Review times',target='slide 2',page=1,claim='Example',clip=[30,290,240,420])
    invoke("locate",t/'source.pdf',put(t/'blank.json',[row]),out)
    a=get(out/'source-audit.json')
    assert a['status']=='partial' and not a['evidence'][0].get('image'),"Uniform blank crop accepted as evidence"
    row['clip']=[20,25,355,235]
    invoke('locate',t/'source.pdf',put(t/'valid.json',[row]),t/'valid',code=0)
    e=get(t/'valid/source-audit.json')['evidence'][0]
    assert e['image_sha256']==hashlib.sha256((t/'valid'/e['image']).read_bytes()).hexdigest()
    doc=dict(mode="new",seconds=30,count=1,slides=[dict(layout=1,title="Measured review time",body=["Source panel"],notes="Review the panel with the caption.",seconds=30,evidence=["p.1 Fig.1"],figure="valid/"+e["image"],image_sha256=e["image_sha256"])])
    invoke("deck","build",put(t/'plan.json',doc),t/'deck',code=0)
    invoke("compare",t/'plan.json',t/'deck',code=0)
    doc['slides'][0]['image_sha256']="0"*64
    invoke("compare",put(t/'stale.json',doc),t/'deck',code=1)
    invoke("compare",t/'plan.json',t/'deck',code=0)
    row['quote']='Missing caption' 
    invoke('locate',t/'source.pdf',put(t/'wrong.json',[row]),t/'wrong',code=1)
    assert not get(t/'wrong/source-audit.json')['evidence'][0].get('image')
if __name__=="__main__":
    if not __debug__:raise RuntimeError("Run without optimization to enable checks")
    with tempfile.TemporaryDirectory() as folder:
        verify(Path(folder))
    print("PASS")
