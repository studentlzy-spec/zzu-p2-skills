"""Exercise local synthetic notation, including visibility and retention failures."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json,hashlib,subprocess,sys
from copy import deepcopy
from lxml import etree as ET
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base.parent/'scripts'))
import layout,subject,pixels,deliver,bindings
def read(p):return json.loads(p.read_text(encoding='utf8'))
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False),encoding='utf8')
def run(work,name,root,plan):
    path=work/(name+'.json')
    write(path,plan)
    cp=subprocess.run([sys.executable,'-B',str(base.parent/'scripts/atlas.py'),str(path),'--case',str(base/'case.json'),
                       '--root',str(root),'--work',str(work/(name+'-work')),'--out',str(work/name)],capture_output=True,timeout=80)
    if cp.returncode!=int(bool(plan.get('source_svg'))):raise RuntimeError(cp.stdout[-320:],cp.stderr[-260:])
    return read(work/name/'result.json')
def test(folder):
    draft=read(base/'input.json')
    report=run(folder,'draft',base,draft)
    svg=folder/'draft/figure.svg';frozen=svg.read_bytes()
    errors=[]
    subject.normalize(draft,base,errors);layout.prepare(draft,base,errors)
    wire=layout.readback(svg,draft,errors)
    assert not errors,errors
    text='Two branches and one return at S'
    (folder/'note.txt').write_text(text,encoding='utf8')
    revised=dict(source_svg='draft/figure.svg',source_sha256=hashlib.sha256(frozen).hexdigest(),claim=text,boundary=draft['boundary'],
                 change_reason='Apply the specified shorter heading only',edits=[dict(id='heading',text=text)],
                 citations=[dict(id='order',locator='line 1',file='note.txt',quote=text)],bindings=[dict(id='heading',text=text,ref='order')])
    changes=run(folder,'edition',folder,revised)
    assert changes['status']=='partial' and any('Foreign SVG' in err for err in changes['exceptions'])
    assert changes['compliance_checks']['actual']['pixel_check']['status']=='not_run'
    assert len(changes['change_record'][0]['changes'])==1 and (folder/'edition/before.svg').read_bytes()==frozen
    assert svg.read_bytes()==frozen
    print('Single heading edit, frozen input and real exported previews verified')
    # Occlude an actual wire with a white rectangle without altering its id or geometry.
    dom=bindings.parse(svg)
    (x,y),(u,v)=wire['routes']['rs'][:2]
    ET.SubElement(dom,'{http://www.w3.org/2000/svg}rect',x=str(x+2),y=str(y-6),width=str(u-x-4),height='12',fill='white')
    covered=folder/'covered.svg';covered.write_bytes(ET.tostring(dom))
    assert deliver.main([str(covered),str(folder/'proof'),'--dpi','180'])==0
    issues=[]
    pixels.sample(folder/'proof/covered.png',covered,draft,wire,issues)
    assert 'PNG wire hidden or wrong stroke rs' in issues,issues
    print('Overpainted wire found despite intact SVG ids')
    for attr,idx,key,replacement,word in [('nodes',1,'compartment','outside','wrong compartment'),('edges',6,'kind','arrow','sign mismatch'),
                                         ('edges',3,'src','r','branch mismatch'),('edges',6,'dst','r','feedback'),('nodes',6,'entity_type','protein','source identity')]:
        p=read(base/'input.json')
        p[attr][idx][key]=replacement
        issues=[]
        subject.normalize(p,base,issues);layout.prepare(p,base,issues);subject.check(p,issues)
        assert any(word in t for t in issues),(word,issues)
    print('Wrong compartment, marker, branch, feedback and entity type detected')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions must be enabled')
    with TemporaryDirectory() as folder:test(Path(folder))
