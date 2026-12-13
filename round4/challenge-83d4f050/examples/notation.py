"""Synthetic symbol key only. The expected semantics do not come from the renderer."""
import sys,json,hashlib,subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
from lxml import etree as ET
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'scripts'))
import layout,bindings,subject
rows=[('binding','plain','Binding'),('association','assoc','Association'),
      ('activation','arrow','Activation'),('inhibition','stop','Inhibition'),
      ('modification','modify','Modification'),('transport','transfer','Transport'),
      ('recruitment','recruit','Recruitment'),('proposed','dashed','Proposed')]
def run(base):
    base.mkdir(exist_ok=True,parents=True)
    assert not (base/'chart').exists()
    records=['Symbol key for eight unrelated visual conventions.']+[f'{word} uses {mark}.' for _,mark,word in rows]
    (base/'key.txt').write_text('\n'.join(records),encoding='utf8')
    spec=dict(width=1500,height=660,dpi=135,title='Eight symbols in independent examples',title_ref='k0',
              claim='Examples show different link semantics.',boundary='Fictional labels. No scientific claim.',
              citations=[dict(id='k'+str(i),file='key.txt',locator='row '+str(i+1),quote=t,start=i+1,end=i+1) for i,t in enumerate(records)],
              nodes=[],edges=[],legend={},must_include=dict(connections={}))
    for i,(meaning,kind,label) in enumerate(rows):
        lane,row=divmod(i,4)
        ref='k'+str(i+1)
        a,b='A'+str(i+1),'B'+str(i+1)
        for j,key in enumerate((a,b)):
            spec['nodes'].append(dict(id=key,canonical=key,entity_type='symbol',ref=ref,label=key,
                box=[58+728*lane+494*j,100+123*row,143,68],basis=records[i+1]))
        edge=dict(id='e'+str(i),src=a,dst=b,relation=meaning,label=label,ref=ref,basis=records[i+1],src_side='right',dst_side='left')
        if meaning=='transport':
            spec['nodes'][-1].update(canonical=a,state='symbol at second location',label=a+' (ii)')
            edge['location_basis']='Symbolic sites only'
        spec['edges'].append(edge)
        spec['legend'][kind]=label
        spec['must_include']['connections'][edge['id']]=dict(src=a,dst=b,relation=meaning)
    plan=base/'plan.json'
    plan.write_text(json.dumps(spec,indent=2),encoding='utf8')
    cmd=[sys.executable,'-B',str(here.parent/'scripts/atlas.py'),str(plan),'--case',str(here/'case.json'),'--root',str(base),'--work',str(base/'work'),'--out',str(base/'chart')]
    result=subprocess.run(cmd,capture_output=True,timeout=60)
    if result.returncode:raise ValueError(result.stdout[-800:],result.stderr[-450:])
    svg=base/'chart/figure.svg'
    issues=[]
    subject.normalize(spec,base,issues);layout.prepare(spec,base,issues)
    layout.readback(svg,spec,issues)
    assert not issues,issues
    for i,(name,kind,_) in enumerate(rows):
        alt=deepcopy(spec)
        alt['edges'][i]['relation']=rows[(i+1)%8][0]
        errors=[]
        layout.validate(alt,errors)
        assert any('violates source relation' in e for e in errors),errors
        dom=bindings.parse(svg)
        link=dom.xpath("//*[@id=$k]",k='edge-e'+str(i))[0]
        if kind in ('plain','assoc'):
            ET.SubElement(link,'{http://www.w3.org/2000/svg}polygon',points='0,0 1,2 1,3')
        elif kind=='recruit':link.remove(link.find('{*}circle'))
        elif kind=='dashed':link.find('{*}polyline').set('stroke-dasharray','10 3 2 3')
        elif kind=='stop':link.find('{*}line').set('x1','0')
        elif kind=='transfer':link.remove(link.findall('{*}polyline')[1])
        else:link.remove(link.find('{*}polygon'))
        f=base/'mutated.svg'
        f.write_bytes(ET.tostring(dom))
        errors=[]
        layout.readback(f,spec,errors)
        assert any('e'+str(i) in e for e in errors),(name,errors)
        print(name,'OK; detected incorrect planned relation and mutated output:',errors[0])
    print('8/8 visual conventions read back, 16 mutations rejected.')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    if len(sys.argv)>1:run(Path(sys.argv[1]))
    else:
        with TemporaryDirectory() as d:run(Path(d))
