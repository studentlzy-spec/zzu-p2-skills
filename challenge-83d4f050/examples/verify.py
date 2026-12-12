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
    (t/'original.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" width="384" height="192" viewBox="0 0 384 192"><rect width="384" height="192" fill="white"/><g id="block"><rect x="90" y="50" width="204" height="90" rx="14" fill="#e3f0ff"/><text id="caption" x="128" y="105" font-size="26" fill="#085172">Review A</text></g><circle id="keep" cx="340" cy="96" r="12" fill="#cd670c"/></svg>',encoding='utf8')
    put(t/'edits.json',[dict(id='caption',text='Review B')])
    raw=(t/'original.svg').read_text(encoding='utf8').replace('<circle id="keep"', '<circle style="fill:url(#gone)" id="keep"')
    (t/'broken.svg').write_text(raw,encoding='utf8')
    invoke("deliver",t/'broken.svg',out)
    a=get(out/'broken.audit.json')
    assert a['status']=='partial' and any('gone' in str(z) for z in a['issues']),"Dangling SVG reference accepted"
    (t/'quoted.svg').write_text(raw.replace("url(#gone)","url( '#gone' )"),encoding='utf8')
    invoke("deliver",t/'quoted.svg',t/'quotes',code=1)
    assert not get(t/'quotes/quoted.audit.json')["references"]["resolved"]
    invoke("deliver",(t/'original.svg'),t/'fixed' ,'--edits',(t/'edits.json'),code=0)
    a=get(t/'fixed/original.audit.json')
    assert a['changes'][0]['before']['text']=='Review A' and a['changes'][0]['after']['text']=='Review B'
if __name__=="__main__":
    if not __debug__:raise RuntimeError("Run without optimization to enable checks")
    with tempfile.TemporaryDirectory() as folder:
        verify(Path(folder))
    print("PASS")
