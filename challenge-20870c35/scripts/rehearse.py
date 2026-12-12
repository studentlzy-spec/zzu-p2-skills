"""Check claims, rehearsed times and operational constraints in a talk plan."""
import json,sys
from pathlib import Path

def audit(plan,out):
    p=json.loads(plan.read_text(encoding="utf8"))
    pages=p["slides"]
    problems=[]
    timeline=[]
    total=0
    if len(pages)!=p['count']:problems.append("Page count differs from fixed request")
    if not p.get("audience") or not p.get("goal"):problems.append("Specify both audience and goal")
    for i,slide in enumerate(pages,1):
        missing=[k for k in ('evidence','notes','seconds','takeaway','transition','limit') if not slide.get(k)]
        if missing:problems.append(f"Page {i} needs {missing}")
        n=slide.get("seconds",0)
        if type(n)!=int or n<=0:problems.append(f"Invalid seconds page {i}"); n=0
        if slide.get("notes") and slide["notes"].strip() in slide.get("body",[]):problems.append(f"Page {i} reads a bullet verbatim")
        timeline.append(dict(slide=i,start=total,end=total+n,takeaway=slide.get("takeaway"),transition=slide.get("transition"),evidence=slide.get("evidence")))
        total+=n
    if total!=p["seconds"]:problems.append(f"Revise the page budget by {p['seconds']-total} seconds")
    questions=p.get('questions',[])
    if not questions:problems.append('No audience questions prepared')
    for q in questions:
        if not all(q.get(k) for k in ("question","answer","page","ref")) or q["page"] not in range(1,len(pages)+1):problems.append("Unanchored Q&A")
    rec=dict(status='partial' if problems else 'ok',issues=problems,audience=p.get("audience"),goal=p.get("goal"),timeline=timeline,questions=questions,seconds=total)
    out.mkdir(exist_ok=True,parents=True)
    (out/"rehearsal.json").write_text(json.dumps(rec,indent=2,ensure_ascii=False),encoding='utf8')
    print(rec['status'],problems)
    return int(bool(problems))
if __name__=='__main__':sys.exit(audit(*map(Path,sys.argv[1:3])))
