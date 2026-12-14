"""Reopen an edited Matplotlib SVG against binding.json from the original run."""
import argparse
import json
from pathlib import Path
from chartlib.barcheck import check_expected_svg
from chartlib.util import sha256_file

def verify(binding, svg, csv=None):
    data=json.loads(Path(binding).read_text(encoding='utf-8-sig'))
    ref=data.get('bar_geometry') or {}
    if not ref.get('complete') or not ref.get('bars'):
        raise ValueError('Generate the original bar SVG and its binding.json first.')
    marks={m['gid']:m for m in data['bindings']}
    expected=[dict(id=b['id'],**b['expected']) for b in ref['bars']]
    if set(marks)!={b['id'] for b in expected} or len(marks)!=len(expected):
        raise ValueError('Mark and bar inventories disagree.')
    if csv and (not data['source'].get('sha256') or sha256_file(str(csv))!=data['source']['sha256']):
        raise ValueError('Source version changed. Rebuild from the reviewed CSV.')
    report=check_expected_svg(str(svg),expected)
    report['source_verified']=bool(csv)
    report['svg_sha256']=sha256_file(str(svg))
    if report.get('page')!=ref.get('page'):
        report.update(status='fail',complete=False,reason='SVG page size changed or unavailable')
    for bar in report['bars']:
        bar['source_cells']={k:marks[bar['id']].get(k) for k in ('x','y','yerr')}
    return report

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('binding')
    ap.add_argument('svg')
    ap.add_argument('--csv')
    a=ap.parse_args()
    try:
        result=verify(a.binding,a.svg,a.csv)
    except (ValueError,OSError,KeyError,TypeError) as exc:
        result={'status':'fail','complete':False,'reason':str(exc)}
    print(json.dumps(result,ensure_ascii=False,indent=2))
    raise SystemExit(0 if result['complete'] else 1)
