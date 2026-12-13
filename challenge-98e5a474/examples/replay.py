"""End-to-end, local, synthetic. No external services or formal test fixtures."""
import json,sys,tempfile,shutil,hashlib,subprocess
from pathlib import Path
from xml.etree import ElementTree as ET
here=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text(encoding='utf8'))
def dump(p,t):p.write_text(json.dumps(t,ensure_ascii=False),encoding='utf8')
def run(root,name,plan,code=0,verify=False):
    out=root/name
    p=root/(name+'.json')
    dump(p,plan)
    cmd=[sys.executable,'-B',str(here.parent/'scripts/atlas.py'),str(p),'--case',str(here/'case.json'),
         '--root',str(root),'--work',str(root/(name+'-work')),'--out',str(out)]
    if verify:cmd.append('--verify')
    result=subprocess.run(cmd,capture_output=True,text=True,timeout=70)
    assert result.returncode==code,(result.stdout[-300:],result.stderr[-300:])
    audit=read(out/'result.json')
    assert audit['status']==('ok' if code==0 else 'partial')
    return audit

def check(root):
    for k in ('record.txt','readout.csv'):
        if (here/k).exists():shutil.copyfile(here/k,root/k)
    p=read(here/'input.json')
    audit=run(root,'draft',p)
    source=root/'draft/figure.svg'
    frozen=source.read_bytes()
    q=dict(source_svg='draft/figure.svg',source_sha256=hashlib.sha256(frozen).hexdigest(),
           claim=p['claim'],boundary=p['boundary'],change_reason='Repeat the source statement in a shorter heading',
           citations=p['citations'],dpi=300)
    text=p['claim']
    q.update(bindings=[dict(id='heading',ref=p['title_ref'],text=text)],
             edits=[dict(id='heading',text=text)])
    edited=run(root,'edit',q)
    assert len(edited['change_record'][0]['changes'])==1 and source.read_bytes()==frozen
    assert (root/'edit/before.svg').read_bytes()==frozen
    # A real unauthorized XML edit made on a disposable copy must fail the second read.
    path=root/'edit/figure.svg'
    path.write_bytes(path.read_bytes().replace(b'#006e71',b'#777777',1))
    fail=run(root,'edit',q,1,True)
    assert any('outside requested scope' in s for s in fail['exceptions'])
    print('Original preserved, single-label patch exported, extra color change detected')
    if 'node_table' in p:
        data=root/'readout.csv'
        data.write_bytes(data.read_bytes().replace(b'2.0,s',b'3.5,s').replace(b'input,Raw frames,signal',b'input,Raw frames,memory'))
        new=run(root,'changed',p)
        tree=ET.parse(root/'changed/figure.svg')
        assert '3.5 s' in list(tree.getroot().itertext())
        assert tree.find(".//*[@id='box-input']").get('fill')==tree.find(".//*[@id='swatch-memory']").get('fill')
        print('Changed table drove quantity and class color')
        p['edges'][-1]['kind']='arrow'
        fail=run(root,'wrong',p,1)
        assert any('T-bar' in x for x in fail['exceptions'])
        print('Wrong sign rejected')
    else:
        p['edges'][0]['src_port']='data'
        last=p['edges'][-1]
        last['src'],last['dst']=last['dst'],last['src']
        fail=run(root,'wrong',p,1)
        assert any('unknown src_port' in x for x in fail['exceptions'])
        assert any('violates source' in x for x in fail['exceptions'])
        print('Wrong port and reversed return identified')
    assert (root/'draft/figure.svg').read_bytes()==frozen
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run with assertions enabled')
    with tempfile.TemporaryDirectory() as root:check(Path(root))
