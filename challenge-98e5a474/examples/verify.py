"""Run a local regression example with synthetic files only. No platform inputs."""
import sys, json, subprocess, hashlib, tempfile
from pathlib import Path
from xml.etree import ElementTree as E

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
    p=get(src/'examples/scene.json')
    for e,label in zip(p['edges'],['Send 8 min','Return 6 min']):e["label"]=label
    invoke('scene',put(t/'plan.json',p),out,code=0)
    root=E.parse(out/'scene.svg')
    assert all(s in list(root.getroot().itertext()) for s in ['Send 8 min','Return 6 min']),"Edge-specific texts silently absent"
    assert [v["status"] for v in get(out/'scene-audit.json')['labels']]==["placed","placed"]
    p['edges'][0]['label']='Not enough room '*26
    invoke('scene',put(t/'wide.json',p),t/'wide',code=1)
    invoke('deliver',out/'scene.svg',t/'preview','--dpi','120',code=0)
if __name__=="__main__":
    if not __debug__:raise RuntimeError("Run without optimization to enable checks")
    with tempfile.TemporaryDirectory() as folder:
        verify(Path(folder))
    print("PASS")
