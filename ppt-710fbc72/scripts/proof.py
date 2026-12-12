"""Render the actual editable file. No substitute reconstruction."""
from pathlib import Path
import argparse, tempfile, json, hashlib, shutil, subprocess, sys
import fitz
from pptx import Presentation

def render(deck,out,existing=None):
    out.mkdir(exist_ok=True,parents=True)
    log=dict(status='partial',source_sha256=hashlib.sha256(deck.read_bytes()).hexdigest(),files=[],issues=[])
    try:
        with tempfile.TemporaryDirectory() as tmp:
            temp=Path(tmp).resolve()
            if existing:
                pdf=existing
                log['renderer']='Externally exported PDF supplied by operator. Verify version match.'
            else:
                office=shutil.which('soffice') or shutil.which('libreoffice')
                if not office:raise OSError("Use LibreOffice or provide --pdf exported from the same file")
                subprocess.run([office,'--headless','-env:UserInstallation='+(temp/'profile').as_uri(),'--convert-to','pdf','--outdir',str(temp),str(deck.resolve())],timeout=95,check=True,capture_output=True)
                pdf=temp/(deck.stem+'.pdf')
                log["renderer"]=Path(office).name
            with fitz.open(pdf) as doc:
                if not doc.is_pdf or len(doc)!=len(Presentation(deck).slides):raise ValueError('PDF slide count mismatch')
                for i,page in enumerate(doc,1):
                    img=page.get_pixmap(dpi=115,alpha=False)
                    if img.is_unicolor:log['issues'].append('Uniform slide '+str(i))
                    target=out/f'page-{i:02d}.png'
                    img.save(target)
                    log['files'].append(target.name)
                log['fonts']=sorted({f[3] for p in doc for f in p.get_fonts()})
            dest=out/(deck.stem+'.pdf')
            if pdf.resolve()!=dest.resolve():shutil.copyfile(pdf,dest)
            log['pdf_sha256']=hashlib.sha256(dest.read_bytes()).hexdigest()
            log['files'].append(dest.name)
            if not log["issues"]:log["status"]="ok"
    except Exception as exc:
        log['issues'].append(str(exc))
    (out/'render-audit.json').write_text(json.dumps(log,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(log,ensure_ascii=False))
    return int(log['status']!='ok')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument("deck",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--pdf",type=Path)
    a=p.parse_args()
    sys.exit(render(a.deck,a.out,a.pdf))
