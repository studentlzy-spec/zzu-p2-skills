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
    p=get(src/'examples/summary.json')
    p["comparison"]=dict(operation="difference",value=2,unit='min',ref="demo rows 1-2")
    invoke("summary",put(t/'bad.json',p),t/'bad')
    assert get(t/'bad/summary-audit.json')['status']=='partial',"Reversed difference accepted"
    assert E.parse(t/'bad/summary.svg').find(".//*[@id='comparison']") is None
    p["comparison"]["value"]=-2
    invoke('summary',put(t/'plan.json',p),out,code=0)
    assert get(out/'summary-audit.json')['comparison']['valid']
    assert E.parse(out/'summary.svg').find(".//*[@id='comparison']") is not None
    invoke('deliver',out/'summary.svg',t/'preview','--dpi','96',code=0)
    p["pair"][0].pop("ref")
    invoke('summary',put(t/'missing.json',p),t/'missing',code=1)
    assert not get(t/'missing/summary-audit.json')['comparison']['valid']
if __name__=="__main__":
    if not __debug__:raise RuntimeError("Run without optimization to enable checks")
    with tempfile.TemporaryDirectory() as folder:
        verify(Path(folder))
    print("PASS")
