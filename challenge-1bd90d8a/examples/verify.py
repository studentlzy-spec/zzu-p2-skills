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
    p=dict(kind="line",csv="observations.csv",x="t",xlabel="Time",xunit="s",ylabel="Travel",yunit="m",series=[dict(y="distance",label="Series A")])
    (t/'observations.csv').write_text('t,distance\n0,2\n1,4\nNA,6\n10,12\n',encoding='utf8')
    invoke("chart",put(t/"plan.json",p),out)
    j=get(out/'chart-audit.json')
    assert j['mapping']['x_type']=='numeric' and [r['x'] for r in j['series'][0]['rows']]==[0,1,10] and j['status']=='partial',"Missing x silently changes time axis into equally spaced categories"
    assert j["exclusions"][0]["raw"]=="NA"
    p.update(x_type="categorical",kind="bar")
    (t/'observations.csv').write_text('t,distance\n001,2\n010,4\n050,6\nNA,1\n',encoding='utf8')
    invoke('chart',put(t/'categorical.json',p),t/'labels',code=0)
    assert get(t/'labels/chart-audit.json')['mapping']['x_categories']==['001','010','050','NA']
if __name__=="__main__":
    if not __debug__:raise RuntimeError("Run without optimization to enable checks")
    with tempfile.TemporaryDirectory() as folder:
        verify(Path(folder))
    print("PASS")
