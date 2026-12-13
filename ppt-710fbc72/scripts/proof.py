"""Render the actual editable file. No substitute reconstruction."""
from pathlib import Path
import argparse, tempfile, json, hashlib, shutil, subprocess, sys
import fitz
from pptx import Presentation

def clean(text):
    import unicodedata
    return "".join(unicodedata.normalize("NFKC",text).replace("\u00ad","").split())

def visible_text(shapes):
    for shape in shapes:
        if getattr(shape,"has_text_frame",False):
            for paragraph in shape.text_frame.paragraphs:
                if paragraph.text.strip():yield shape.shape_id,paragraph.text
        if getattr(shape,"has_table",False):
            for row in shape.table.rows:
                for cell in row.cells:
                    if cell.text.strip():yield shape.shape_id,cell.text
        if hasattr(shape,"shapes"):yield from visible_text(shape.shapes)

def verify_slide(page,deck,number,log):
    # Dimensions are EMU in the editable source and points in the PDF.
    w,h=deck.slide_width/12700,deck.slide_height/12700
    if max(abs(w-page.rect.width),abs(h-page.rect.height))>1:
        log["issues"].append(f"Page {number}: PDF size differs from slide")
    actual=clean(page.get_text())
    missing=[]
    seen=list(visible_text(deck.slides[number-1].shapes))
    for sid,line in seen:
        token=clean(line)
        if token and token not in actual:
            missing.append(dict(shape_id=sid,excerpt=line[:120]))
    if missing:log["issues"].append(f"Page {number}: check missing or outlined text in {len(missing)} fragment(s)")
    spans=[sp for block in page.get_text('dict')['blocks'] for row in block.get('lines',[]) for sp in row['spans'] if sp['text'].strip()]
    if '\ufffd' in actual:log['issues'].append(f'Page {number}: replacement glyph in PDF')
    risk=[]
    for i,sp in enumerate(spans):
        box=fitz.Rect(sp['bbox'])
        if box.x0<-1 or box.y0<-1 or box.x1>w+1 or box.y1>h+1:
            risk.append(dict(text=sp['text'][:70],check='page edge'))
        for prev in spans[:i]:
            other=fitz.Rect(prev['bbox'])
            if min(box.get_area(),other.get_area())>1 and (box&other).get_area()>.44*min(box.get_area(),other.get_area()):
                risk.append(dict(text=sp['text'][:70],other=prev['text'][:70],check='possible text overlap'))
    log.setdefault("pages",[]).append(dict(page=number,fragments=len(seen),unmatched=missing,
        visual_flags=risk[:25],smallest_text_pt=min((round(sp['size'],2) for sp in spans),default=None),
        fonts=sorted(set(s['font'] for s in spans)),
        pdf_size_pt=list(page.rect)[2:],source_size_pt=[w,h],
        text_layer=bool(actual),scope="Text frames and table cells. Inspect charts, images and glyphs separately."))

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
                slides=Presentation(deck)
                if not doc.is_pdf or len(doc)!=len(slides.slides):raise ValueError('PDF slide count mismatch')
                for i,page in enumerate(doc,1):
                    verify_slide(page,slides,i,log)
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
