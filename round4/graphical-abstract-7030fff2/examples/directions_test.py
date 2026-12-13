"""Mutate geometry and its declared binding together, holding the synthetic evidence fixed."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json,sys,copy
from lxml import etree as ET
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/'scripts'))
import direction,compose,bindings
def test(out):
    spec=json.loads((root/'links.json').read_bytes())
    ledger=[{'id':'link-1','ref':'E3','from':'Task','to':'Queue','kind':'directed','basis':'Synthetic delivery order'}]
    spec['relations']=[dict(ledger[0],label='moves')]
    original=out/'original.svg'
    issues=[]
    rows=compose.layout(spec,original,issues)['bindings']
    assert not issues,issues
    def trial(name,kind,d,good,mirror=False):
        dom=ET.parse(str(original))
        p=dom.xpath("//*[@id='link-1']")[0]
        p.set('d',d)
        target=copy.deepcopy(rows)
        for r in target:
            if r['id']=='link-1':r['attrs']['d']=d
        if mirror:
            for k in ['link-1-left','link-1-right']:
                t=dom.xpath("//*[@id=$key]",key=k)[0]
                t.set('x',str(1713-int(t.get('x'))))
            p.set('transform','translate(1713 313) scale(-1 1)')
            for r in target:
                if r['id']=='link-1':r['attrs']['transform']=p.get('transform')
        svg=out/(name+'.svg')
        dom.write(str(svg),encoding='utf8')
        table=out/'bindings.json'
        table.write_text(json.dumps(target),encoding='utf8')
        assert bindings.check(svg,table,out/'out.json')==0
        audit=direction.audit(svg,[dict(ledger[0],kind=kind)],{'E3':{'check':'located'}})
        assert (audit['status']=='ok')==good,(name,audit)
        print(name,audit['status'],audit['issues'])
    arrow='M725 0 H988 M992 0 L978 -7 L978 7 Z'
    trial('original','directed',arrow,True)
    trial('mirrored','directed',arrow,True,True)
    trial('reversed','directed','M725 0 H988 M720 0 L734 -7 L734 7 Z',False)
    trial('stop','inhibit','M725 0 H988 M988 -10 L988 10',True)
    trial('wrong-stop','inhibit','M725 0 H988 M725 -10 L725 10',False)
    trial('no-arrow','association','M725 0 H988',True)
    trial('spurious-arrow','association',arrow,False)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run without optimization')
    with TemporaryDirectory() as d:test(Path(d))
