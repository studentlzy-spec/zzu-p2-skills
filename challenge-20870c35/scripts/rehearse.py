"""Check claims, rehearsed times and operational constraints in a talk plan."""
import json,sys
from pathlib import Path

def ref_links(ref,evidence):
    items = evidence if isinstance(evidence,list) else [evidence]
    ref = ref.strip()
    return any(isinstance(v,str) and (v.strip() == ref or
               (v.strip().startswith(ref) and v.strip()[len(ref):len(ref)+1] in (',','，',':','：',' ','/','(', '（')))
               for v in items)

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
    if not isinstance(questions,list):
        problems.append("questions must be a list")
        questions=[]
    for qi,q in enumerate(questions,1):
        if not isinstance(q,dict):
            problems.append(f"Question {qi} must be an object");continue
        if not str(q.get("question") or "").strip() or not str(q.get("answer") or "").strip():
            problems.append(f"Question {qi} missing question or answer");continue
        page=q.get("page")
        if type(page)!=int or not 1<=page<=len(pages):
            problems.append(f"Question {qi} page {page!r} is not a 1-based page in plan");continue
        ref=q.get("ref")
        if not isinstance(ref,str) or not ref.strip() or not ref_links(ref,pages[page-1].get("evidence")):
            problems.append(f"Question {qi} ref {ref!r} is not linked to evidence on page {page}")
    rec=dict(status='partial' if problems else 'ok',issues=problems,audience=p.get("audience"),goal=p.get("goal"),timeline=timeline,questions=questions,seconds=total)
    out.mkdir(exist_ok=True,parents=True)
    (out/"rehearsal.json").write_text(json.dumps(rec,indent=2,ensure_ascii=False),encoding='utf8')
    print(rec['status'],problems)
    return int(bool(problems))
if __name__=='__main__':sys.exit(audit(*map(Path,sys.argv[1:3])))
