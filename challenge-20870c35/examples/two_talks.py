"""Two speaking plans from one fictional source. No formal task materials."""
from pathlib import Path
import json,sys
from pptx import Presentation

folder=Path(sys.argv[1])
folder.mkdir(parents=True,exist_ok=True)
def save(name,obj):
    (folder/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
source=['A and B reviewed the same synthetic file once.',
        'A took 8 min and B took 6 min.',
        'The record covers one file and contains no quality ratings.']
(folder/'brief.txt').write_text('\n'.join(source),encoding='utf8')
template=folder/'template.pptx'
if not template.exists():Presentation().save(template)
save('case.json',dict(case_id='TEACHING-ONLY',output_contract=[
    'case_id','editable_presentation','page_evidence','speaker_notes','render_checks','questions','time_budget','status','exceptions']))
def page(i,role,title,body,why,notes,transition,seconds,cue):
    ref='brief.txt line '+str(i)
    return dict(layout=1,role=role,title=title,takeaway=title,body=body,why=why,notes=notes,transition=transition,
                limit='One file, no quality ratings.',strength='Single descriptive comparison',seconds=seconds,
                cue=cue,pause_seconds=2,materials=[dict(file='brief.txt',locator=ref,start=i,end=i,quote=source[i-1],
                basis=why,values=['8 min','6 min'] if i==2 else [])])
design=page(1,'design','What makes this a paired comparison?',['The input file was identical.','Each path was timed once.'],
    'Methods trainees need to identify the comparison unit before interpreting a difference.',
    'Holding the file fixed makes the two durations easier to compare. It does not control for order, prior familiarity or different reviewers.',
    'Keep that limitation in mind when we compare elapsed time.',22,'Ask which variables stayed fixed.')
result=page(2,'result','B took less time on this file',['Path A took 8 min.','Path B took 6 min.'],
    'Both audiences need the original quantities and units.',
    'The gap is two minutes for this particular file. We can describe the pair, but we cannot tell how much times vary across files.',
    'What would we still need to know before acting?',22,'Read both durations before interpreting the gap.')
limit=page(3,'decision','Speed alone cannot settle the choice',['One file was reviewed.','Quality was not assessed.'],
    'The decision turns on the missing measure, not just the recorded speed.',
    'I would keep the current process until quality is compared on more files. That recommendation is separate from what the record establishes.',
    'Which quality criterion would matter most?',23,'Invite one objection.')
result.update(layout=3,body_idx=1,figure_idx=2,caption='Timed review  /  brief.txt, line 2',
              chart=dict(labels=['Path A','Path B'],values=[8,6],unit='min',ref='brief.txt line 2',colors=['#284C70','#127468']))
for key in ['seminar','decision']:
    long=key=='seminar'
    pages=[design,result,limit] if long else [dict(result,title='Does a 2-minute gap justify a switch?',body=['8 min for A, 6 min for B.','Only one file was reviewed.'],why='The decision maker needs the observed size of the gap first.'),limit]
    for i,s in enumerate(pages):s['after']=[i] if i else []
    q=[dict(page=len(pages),ref='brief.txt line 3',question='Does the shorter review justify switching?',
            answer='No. The record contains no quality ratings and covers just one file.'),
       dict(page=len(pages)-1,ref='brief.txt line 2',question='What was the size of the gap?',
            answer='Two minutes in this pair, with no estimate of variability.')]
    save(key+'.json',dict(mode='new',template='template.pptx',count=len(pages),seconds=sum(s['seconds'] for s in pages),
         qa_seconds=15,slot_seconds=sum(s['seconds'] for s in pages)+15,questions=q,slides=pages,
         audience='Methods trainees' if long else 'Operations lead',
         audience_needs='Define a paired comparison before interpreting the finding.' if long else 'Decide whether to switch this week.',
         goal='Identify the limits of a paired observation' if long else 'Decide whether a process change is warranted',
         decisions=['Explain the design up front to trainees.' if long else 'Open with the observed gap. Move the design detail into discussion.',
                    'Keep the quality caveat on screen in both versions.']))
