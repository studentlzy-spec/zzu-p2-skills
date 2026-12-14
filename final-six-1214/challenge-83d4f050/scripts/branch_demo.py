"""Synthetic layout regression: crossed pairs, two lanes, no subject-matter inference."""
from copy import deepcopy
from figure import render
from pathlib import Path
import sys,json

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    spec=dict(title='Matched branches',subtitle='Illustrative identities and relationships for a layout test',
        groups=[dict(id='U',label='First row'),dict(id='V',label='Second row')],
        nodes=[dict(id=i,label='Object '+i,type='entity',compartment=k) for k,order in [('U','ABC'),('V','XYZ')] for i in order],
        edges=[{'id':'e'+a,'from':a,'to':b,'rel':'association'} for a,b in zip('ABC','ZYX')])
    records=[]
    for locked,name in [(True,'fixed'),(False,'auto')]:
        data=deepcopy(spec);data['lock_layout']=locked;notes=[]
        svg,info=render(data,notes)
        pick=info['layout_selection']
        observed=next(t for t in pick['tested'] if t['name']==pick['chosen'])
        assert not notes and not observed['missing'] and not observed['unplaced_labels'],notes
        assert [(e['from'],e['to'],e['rel']) for e in data['edges']]==[(a,b,'association') for a,b in zip('ABC','ZYX')]
        (out/(name+'.svg')).write_text(svg,encoding='utf8')
        records.append(observed)
    assert records[1]['turns']<records[0]['turns'] and not records[1]['crossings']
    print(json.dumps(records))
if __name__=='__main__':run(Path(sys.argv[1]))
