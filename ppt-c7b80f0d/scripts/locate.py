"""Check a page-level claim ledger against the actual PDF text. Never treat a textual hit as proof of a claim."""
import sys,json,hashlib
from pathlib import Path
import fitz

def distinct_colors(pixmap,limit=200000):
    """Count sampled distinct pixel colors to detect blank or uniform crops."""
    channels=pixmap.n
    samples=pixmap.samples
    total=len(samples)//channels
    if not total:return 0
    step=max(1,total//limit)
    return len({samples[i*channels:(i+1)*channels] for i in range(0,total,step)})

def check(source,ledger,out):
    issues=[]
    evidence=[]
    out.mkdir(exist_ok=True,parents=True)
    with fitz.open(source) as doc:
        for i,row in enumerate(json.loads(ledger.read_text(encoding="utf8")),1):
            ref=dict(row)
            for stale in ("image","image_sha256","image_pixels","text_hits","pdf_page_pt","status","reason"):
                ref.pop(stale,None)
            evidence.append(ref)
            created=False
            try:
                page_no=row['page']
                if type(page_no)!=int or not 1<=page_no<=len(doc):raise ValueError('invalid 1-based PDF page')
                pg=doc[page_no-1]
                text=" ".join(pg.get_text().split())
                phrase=" ".join(row['quote'].split())
                if not phrase or not row.get('claim') or not row.get("target"):raise ValueError("Missing quote, claim or target")
                pos=text.find(phrase)
                hits=0
                while pos>=0:
                    hits+=1
                    pos=text.find(phrase,pos+1)
                ref.update(text_hits=hits,pdf_page_pt=list(pg.rect))
                if hits!=1:raise ValueError(f"text anchor matched {hits} times; need exactly 1 unique hit")
                if "clip" in row:
                    box=fitz.Rect(row['clip'])
                    if box.is_empty or box.width<=0 or box.height<=0 or not pg.rect.contains(box):raise ValueError('invalid PDF crop geometry')
                    dest=out/f"panel-{i:02d}.png"
                    if dest.exists():raise ValueError(f"output collision, not overwriting {dest.name}")
                    pix=pg.get_pixmap(clip=box,dpi=210,alpha=False)
                    if pix.width<1 or pix.height<1:raise ValueError('empty crop')
                    if distinct_colors(pix)<=1:raise ValueError('blank or uniform-color crop')
                    pix.save(dest)
                    created=True
                    ref.update(image=dest.name,image_pixels=[pix.width,pix.height],image_sha256=hashlib.sha256(dest.read_bytes()).hexdigest())
                ref.update(status="ok")
            except Exception as error:
                if created:
                    (out/f"panel-{i:02d}.png").unlink(missing_ok=True)
                ref.update(status="partial",reason=str(error))
                issues.append(f"Row {i} (page {row.get('page')}, target {row.get('target')}) — {error}")
    if not evidence:issues.append("Empty ledger")
    status="partial" if issues else "ok"
    (out/"source-audit.json").write_text(json.dumps(dict(status=status,issues=issues,source=source.name,sha256=hashlib.sha256(source.read_bytes()).hexdigest(),evidence=evidence),ensure_ascii=False,indent=2),encoding="utf8")
    print(status,issues)
    return int(bool(issues))
if __name__=="__main__":sys.exit(check(*map(Path,sys.argv[1:4])))
