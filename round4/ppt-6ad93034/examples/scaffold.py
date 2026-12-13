"""Create a local, synthetic template and workorders for three demonstrations."""
from pathlib import Path
import shutil,sys
from pptx import Presentation
out=Path(sys.argv[1])
out.mkdir(parents=True,exist_ok=False)
folder=Path(__file__).parent
for f in ('plan.json','order.json','brief.txt','case.json','correct.json','correct-order.json','amendment.txt','adapt.json','adapt-order.json'):
    shutil.copyfile(folder/f,out/f)
Presentation().save(out/'template.pptx')
print('Created demonstration inputs in',out)
