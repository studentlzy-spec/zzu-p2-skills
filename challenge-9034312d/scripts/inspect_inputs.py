"""Read a local case inventory. Never fetch links or modify the inputs."""
import argparse,hashlib,json,re
from pathlib import Path
import fitz
import deliver
def inventory(root,out):
    if root in out.parents or root==out:raise ValueError('choose a separate work folder')
    out.mkdir(exist_ok=True,parents=True)
    rows=[]
    for p in sorted(root.rglob('*')):
        if not p.is_file() or p.is_symlink() or root not in p.resolve().parents:continue
        d=dict(file=p.relative_to(root).as_posix(),sha256=hashlib.sha256(p.read_bytes()).hexdigest())
        rows.append(d)
        try:
            suffix=p.suffix.lower()
            if suffix=='.svg':
                svg=deliver.parse(p.read_bytes()).getroot()
                deliver.validate_tree(svg)
                d['size']=deliver.dimensions(svg)
                d['elements']=[dict(id=e.get('id'),tag=deliver.local(e.tag),
                    text=''.join(e.itertext())[:220] if deliver.local(e.tag) in ('text','tspan','title') else None,
                    attributes={k:v[:260] for k,v in e.attrib.items() if k not in ('id','d')},
                    path=e.getroottree().getpath(e)) for e in svg.iter() if isinstance(e.tag,str)]
            if suffix=='.json':
                obj=json.loads(p.read_text(encoding='utf-8-sig'))
                d['fields']=list(obj) if isinstance(obj,dict) else type(obj).__name__
                if p.name=='case.json':d['output_contract']=obj.get('output_contract')
            if suffix=='.pdf':
                with fitz.open(p) as pdf:
                    d['pages']=len(pdf)
                    for idx,page in enumerate(pdf):
                        f=out/(d['sha256'][:12]+'-p'+str(idx+1)+'.txt')
                        f.write_text(page.get_text(sort=True),encoding='utf8')
        except Exception as exc:d['review']=str(exc)
        print(d['file'],d.get('review',''),d.get('fields',''),d.get('pages',''))
    (out/'inventory.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args()
    inventory(a.root.resolve(),a.out.resolve())
