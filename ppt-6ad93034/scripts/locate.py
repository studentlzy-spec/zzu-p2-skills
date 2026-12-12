"""Check a page-level claim ledger against the actual PDF text. Never treat a textual hit as proof of a claim."""
import sys,json,hashlib
from pathlib import Path
import fitz

def check(source,ledger,out):
    issues=[]
    evidence=[]
    out.mkdir(exist_ok=True,parents=True)
    with fitz.open(source) as doc:
        for i,row in enumerate(json.loads(ledger.read_text(encoding="utf8")),1):
            ref=dict(row)
            evidence.append(ref)
            try:
                page_no=row['page']
                if type(page_no)!=int or not 1<=page_no<=len(doc):raise ValueError('invalid 1-based PDF page')
                pg=doc[page_no-1]
                text=" ".join(pg.get_text().split())
                phrase=" ".join(row['quote'].split())
                if not phrase or not row.get('claim') or not row.get("target"):raise ValueError("Missing quote, claim or target")
                ref.update(text_hits=text.count(phrase),pdf_page_pt=list(pg.rect))
                if ref["text_hits"]!=1:issues.append(f"Row {i} has {ref['text_hits']} exact text matches. Review the page visually.")
                if "clip" in row:
                    box=fitz.Rect(row['clip'])
                    if box.is_empty or box not in pg.rect:raise ValueError('invalid PDF crop')
                    dest=out/f"panel-{i:02d}.png"
                    pg.get_pixmap(clip=box,dpi=210,alpha=False).save(dest)
                    ref.update(image=dest.name,image_sha256=hashlib.sha256(dest.read_bytes()).hexdigest())
            except Exception as error:
                issues.append(f"Row {i} — {error}")
    if not evidence:issues.append("Empty ledger")
    status="partial" if issues else "ok"
    (out/"source-audit.json").write_text(json.dumps(dict(status=status,issues=issues,source=source.name,sha256=hashlib.sha256(source.read_bytes()).hexdigest(),evidence=evidence),ensure_ascii=False,indent=2),encoding="utf8")
    print(status,issues)
    return int(bool(issues))
if __name__=="__main__":sys.exit(check(*map(Path,sys.argv[1:4])))
