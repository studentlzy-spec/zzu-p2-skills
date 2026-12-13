"""Prepare a teaching edit. Read the frozen drawing, change only one visible label."""
from pathlib import Path
import json,sys,shutil,hashlib
def read(f):return json.loads(f.read_text(encoding='utf8'))
where=Path(sys.argv[1])
base=Path(__file__).resolve().parent
first=where/'first'
folder=where/'edit-input'
folder.mkdir(exist_ok=True,parents=True)
for file in ('case.json','timings.csv','brief.txt'):shutil.copyfile(base/file,folder/file)
shutil.copyfile(first/'figure.svg',folder/'initial.svg')
spec=read(base/'comparison.json')
mapping=read(first/'source-map.json')
label='Time to locate the record'
(folder/'request.txt').write_text(label+'\n',encoding='utf8')
spec['citations'].append(dict(id='Edit',file='request.txt',locator='line 1',quote=label))
spec.update(source_svg='initial.svg',measure=label,bindings=mapping['objects'],scale=mapping['scale'],
            change_reason='Revise the measure heading only. Preserve all source values, group labels and bar lengths.',
            edits=[dict(id='measure',text=label)])
for b in spec['bindings']:
    if b['id']=='measure':b.update(text=label,ref='Edit')
(folder/'edit.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2),encoding='utf8')
