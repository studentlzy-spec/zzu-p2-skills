"""Check that master drift alone and last-slide errors are caught. Work in memory or tempdir."""
import sys,json,hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from pptx import Presentation
from pptx.util import Pt
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import consistency,compare
def check(example):
    example=example.resolve()
    file=example/'out/presentation.pptx'
    plan=example/'plan.json'
    source=example/'source.pptx'
    original=hashlib.sha256(file.read_bytes()).hexdigest()
    p=json.loads(plan.read_text(encoding='utf8'))
    p['template']=str(example/'template.pptx')
    before=Presentation(source);after=Presentation(file)
    assert before.slide_width!=after.slide_width and len(after.slides)==4
    a=compare.inventory(before.slides[2]);b=compare.inventory(after.slides[2])
    start=a[str(p['slides'][2]['source_chart_id'])]
    assert any(v.get('workbook')==start['workbook'] and v.get('chart')==start['chart'] for v in b.values())
    assert not consistency.audit(file,p,None)['issues']
    import copy
    from io import BytesIO
    from openpyxl import load_workbook
    ch=after.slides[2].placeholders[2].chart
    book=load_workbook(BytesIO(ch.part.chart_workbook.xlsx_part.blob),read_only=True,data_only=True)
    rows=list(book.active.values)
    book.close()
    assert rows[0][1]==ch.series[0].name=='min'
    assert rows[1:]==list(zip([x.label for x in ch.plots[0].categories],ch.series[0].values))==[('Base',12),('Index',9)]
    for k,wrong in [('title_idx',1),('body_idx',0),('figure_idx',1),('figure_idx',77)]:
        alt=copy.deepcopy(p)
        alt['slides'][2][k]=wrong
        assert any(k in s and 'Page 3' in s for s in consistency.audit(file,alt,None)['issues'])
    print('Chart and workbook agree on categories, units and values. Rejected four slot substitutions.')
    with TemporaryDirectory() as td:
        bad=Path(td)/'offset.pptx'
        deck=Presentation(file)
        last=deck.slides[-1]
        last.shapes.title.left+=Pt(18)
        last.placeholders[12].text='11'
        deck.save(bad)
        issues=consistency.audit(bad,p,None)['issues']
        assert any('Page 4 shifted TITLE' in x for x in issues),issues
        assert any('Page 4 check SLIDE_NUMBER' in x for x in issues),issues
        assert not any('Page 1' in x for x in issues)
        print('Verified a real chart with its original workbook. Detected changes:',issues)
    assert hashlib.sha256(file.read_bytes()).hexdigest()==original
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable checks')
    check(Path(sys.argv[1]))
