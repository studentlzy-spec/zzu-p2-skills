from pathlib import Path as P
import json,fitz
from pptx import Presentation
import sys
b=P(sys.argv[1]);b.mkdir(parents=True,exist_ok=False)
Presentation().save(b/'target.pptx')
source=fitz.open()
p=source.new_page(width=612,height=792)
p.insert_text((62,78),'A paired timing comparison',fontsize=24)
p.insert_text((62,115),'Synthetic example. One archived query was run twice for each method.',fontsize=13)
p.insert_text((62,162),'Table 1. Mean times were 12 min for A and 9 min for B.',fontsize=14)
p.insert_text((62,200),'Only one archive was tested. Accuracy was not measured.',fontsize=13)
p=source.new_page(width=612,height=792)
p.insert_text((62,120),'Figure 1. Mean elapsed time in minutes',fontsize=18)
for i,(lab,n) in enumerate([('A',12),('B',9)]):
 y=150+i*70
 p.insert_text((80,y+24),lab,fontsize=17)
 p.draw_rect(fitz.Rect(110,y,110+30*n,y+34),fill=[.12,.33,.44] if i==0 else [.05,.52,.43],color=None)
 p.insert_text((122+30*n,y+24),str(n),fontsize=18)
p.insert_text((62,319),'Both means use the same query. No error intervals are supplied.',fontsize=13)
source.save(b/'paper.pdf')
def page(title,n,quote,source,notes,**kwargs):
 return dict(title=title,notes=[notes],layout_index=1,master_index=0,seconds=30,slots=dict(title=0,body=1),
  evidence=dict(claim=title,source=source,pdf_page=n,quote=quote),**kwargs)
s=dict(audience='Colleagues',seconds=120,slide_count=4,uncertainty=['Unknown accuracy'],pages=[
 page('How long did one search take?',1,'One archived query was run twice for each method.','Design','The comparison controls the query, not the archive.',bullets=['One archive and one query','Two runs per method']),
 page('B took 3 minutes less',1,'Mean times were 12 min for A and 9 min for B.','Table 1','Read the two observed means. The difference is 12 minus 9.',bullets=['Table 1. Mean elapsed time'],table=dict(headers=['Method','Minutes'],rows=[['A','12'],['B','9']]),must_show=['12','9']),
 page('The figure compares mean time',2,'Both means use the same query.','Figure 1','Look at the right edge of each bar. Error intervals were not supplied.',bullets=['Figure 1. Same query','No precision estimate supplied']),
 page('Accuracy is still unknown',1,'Only one archive was tested. Accuracy was not measured.','Limits','A shorter time need not indicate a better answer.',bullets=['One archive only','Check accuracy before rollout'])])
s['pages'][1]['evidence']['values']=['12 min','9 min']
s['pages'][2]['evidence']['clip']=[44,82,562,336]
(b/'spec.json').write_text(json.dumps(s,indent=2),encoding='utf8')
(b/'case.json').write_text(json.dumps(dict(case_id='synthetic-timing',slide_count=4,seconds=120,audience='Colleagues',output_contract=['case_id','status','editable_source','export_artifact','content_map','compliance_checks','change_record','uncertainty'])),encoding='utf8')
