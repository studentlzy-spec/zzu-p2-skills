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
    p['edges'][0].update(src_side="bottom",dst_side="top")
    invoke('scene',put(t/'plan.json',p),out,code=0)
    j=get(out/'scene-audit.json')
    v=j['routes']['ac']
    assert v[0]==[110,188] and v[-1]==[648,128] and 'ac' in j['ports'],"Specified endpoints ignored"
    invoke('deliver',out/'scene.svg',t/'preview','--dpi','120',code=0)
    assert j["ports"]["ac"]["src_side"]=="bottom" and j["ports"]["ac"]["dst_side"]=="top"
    other=j['routes']['ca']
    for a,b in zip(v,v[1:]):
        for c,d in zip(other,other[1:]):
            assert any(max(min(a[i],b[i]),min(c[i],d[i]))>min(max(a[i],b[i]),max(c[i],d[i])) for i in (0,1))
    p['edges'][0]["src_side"]="invalid"
    invoke("scene",put(t/'bad.json',p),t/'bad',code=1)
if __name__=="__main__":
    if not __debug__:raise RuntimeError("Run without optimization to enable checks")
    with tempfile.TemporaryDirectory() as folder:
        verify(Path(folder))
    print("PASS")
