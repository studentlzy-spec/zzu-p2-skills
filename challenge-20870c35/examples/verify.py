"""Run a local regression example with synthetic files only. No platform inputs."""
import sys, json, subprocess, hashlib, tempfile
from pathlib import Path
from xml.etree import ElementTree as E
from pptx import Presentation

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
    p=get(src/'examples/plan.json')
    invoke('deck','build',put(t/'plan.json',p),out,code=0)
    slides=Presentation(out/'talk.pptx').slides
    q=p['questions'][0]
    expected=[p['slides'][1]['transition'],p['slides'][1]['takeaway'],q['question'],q['answer'],q['ref']]
    n=slides[1].notes_slide.notes_text_frame.text
    assert all(v in n for v in expected),"Presenter view loses transition, takeaway or Q&A"
    assert q['question'] not in slides[0].notes_slide.notes_text_frame.text
    p['questions'][0].pop('ref')
    invoke('rehearse',put(t/'noref.json',p),t/'noref',code=1)
    invoke('deck','build',t/'noref.json',t/'rejected',code=1)
    p["slides"][1]["evidence"]=["Example p.20, Fig.1"]
    p['questions'][0]['ref']='Example p.2'
    invoke('rehearse',put(t/'prefix.json',p),t/'prefix',code=1)
    p['questions'][0]['ref']='Unrelated p.33' 
    invoke('rehearse',put(t/'bad.json',p),t/'bad',code=1)
if __name__=="__main__":
    if not __debug__:raise RuntimeError("Run without optimization to enable checks")
    with tempfile.TemporaryDirectory() as folder:
        verify(Path(folder))
    print("PASS")
