"""Regenerable chart + file-level proof + case result. Offline only."""
from pathlib import Path
import argparse, json, sys, time, shutil, hashlib
import chart, svgcheck, finish

def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def save(path,data):
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')
def snapshot(data):
    return dict(source=data['source']['sha256'],axis={k:data['mapping'].get(k) for k in
                ('x','x_type','x_categories','xlabel','ylabel','yscale','kind')},
                series=[dict(fields=t['fields'],label=t['label'],rows=[
                    [r['row'],r['x'],r['y'],r['raw'],r['bounds']] for r in t['rows']]) for t in data['series']],
                comparisons=data.get('comparisons'),exclusions=data['exclusions'],omissions=data['omissions'])

def main():
    p=argparse.ArgumentParser()
    p.add_argument('spec',type=Path)
    p.add_argument('--case',type=Path,default=Path('/input/case.json'))
    p.add_argument('--out',type=Path,default=Path('/app/output'))
    p.add_argument('--work',type=Path,default=Path('/app/work'))
    p.add_argument('--before',type=Path,help='Prior chart-audit.json for a style-only revision')
    p.add_argument('--verify',action='store_true',help='Recheck the existing files, do not regenerate')
    a=p.parse_args()
    dest=a.out.resolve()
    dest.mkdir(parents=True,exist_ok=True)
    a.work.mkdir(parents=True,exist_ok=True)
    started=time.monotonic()
    problems=[]
    try:
        spec=load(a.spec)
        audit_file=dest/'chart-audit.json'
        if a.before and a.before.resolve()==audit_file:raise ValueError('Use a fresh output directory for a revision')
        if not a.verify:
            rc=chart.main([str(a.spec),str(dest)])
            if rc: raise ValueError('Correct the mapping. '+str(load(audit_file).get('errors',[])))
        data=load(audit_file)
        if data['spec']!=spec:problems.append('Changed spec, rebuild required')
        source=(a.spec.resolve().parent/spec['csv']).resolve()
        if data['source']['sha256']!=chart.sha256_file(source):problems.append('Changed source bytes, rebuild and review')
        for key in ('svg','png','pdf'):
            if data['outputs'][key]['sha256']!=chart.sha256_file(dest/('chart.'+key)):
                problems.append(key+' changed since drawing, inspect and export all formats together')
        proof=svgcheck.audit(dest/'chart.svg',data['geometry_expected'])
        problems+=proof['issues']
        if proof['checked']!=len(data['geometry_expected']): problems.append('Incomplete geometry check')
        problems.extend(data['unresolved'])
        for k in ('exclusions','omissions'):
            if data[k]:problems.append(f'{len(data[k])} {k}. See chart-audit.json for record IDs')
        review=load(a.work/'review.json') if (a.work/'review.json').exists() else {}
        if review and review.get('svg_sha256')!=chart.sha256_file(dest/'chart.svg'):
            problems.append('Review belongs to a different image')
        problems.extend(review.get('unresolved',[]))
        lock={'action':'regenerate','source_sha256':data['source']['sha256'],
              'svg_sha256':chart.sha256_file(dest/'chart.svg'),'spec_sha256':chart.sha256_file(a.spec)}
        if a.before:
            old=load(a.before)
            orig=a.before.parent/'chart.svg'
            lock.update(action='restyle',before_svg_sha256=chart.sha256_file(orig),
                        data_unchanged=snapshot(old)==snapshot(data),
                        changed_fields=sorted(k for k in old['spec'].keys()|spec.keys() if old['spec'].get(k)!=spec.get(k)))
            if not lock['data_unchanged']:problems.append('Source, units, values, intervals or comparison changed during restyle')
            if lock['before_svg_sha256']!=old['outputs']['svg']['sha256']:problems.append('The original chart was modified')
            if not spec.get('change_reason'):problems.append('Document the requested revision')
            lock['reason']=spec.get('change_reason')
        save(dest/'figure-spec.json',dict(spec,csv=str(source)))
        save(dest/'revision.json',lock)
        save(dest/'source-index.json',data['lookup'])
        mapping=dict(axes=data['mapping'],series=data['series'],comparisons=data.get('comparisons',[]),
            reverse='source-index.json',exclusions=data['exclusions'],omissions=data['omissions'])
        fields=dict(editable_source='chart.svg',export_artifact={'png':'chart.png','pdf':'chart.pdf'},
                    content_map=mapping,compliance_checks=dict(data['checks'],actual_geometry=proof),
                    exceptions=problems,export_png='chart.png',export_pdf='chart.pdf',export_svg='chart.svg',
                    data_mapping=mapping,elapsed_seconds=round(time.monotonic()-started,3))
        for key,value in spec.get('contract_values',{}).items():
            if key in fields and fields[key]!=value:
                problems.append('Cannot override a measured result: '+key)
            else:fields[key]=value
        report=dict(kind='drawing',fields=fields,summary=spec.get('summary') or spec.get('title') or data['mapping']['ylabel'],
            files=dict(svg='chart.svg',png='chart.png',pdf='chart.pdf',audit='chart-audit.json',config='figure-spec.json',
                       reverse_index='source-index.json',revision_log='revision.json'),
            sources=[data['source']]+spec.get('sources',[]),evidence=mapping,change_record=[lock],
            uncertainty=spec.get('uncertainty',[]),visual_review=review or {'scope':'Machine checks only. Inspect actual exported labels, colors and spacing.'},
            issues=problems)
        save(a.work/'report.json',report)
        return finish.finish(a.case,a.work/'report.json',dest)
    except Exception as exc:
        case=load(a.case) if a.case.is_file() else {}
        keys=case.get('output_contract',[])
        if isinstance(keys,dict):keys=keys.get('properties',keys)
        result={k:None for k in keys if isinstance(k,str)}
        result.update(case_id=case.get('case_id'),status='partial',exceptions=problems+[str(exc)],
            uncertainty=['Incomplete build. See diagnostics.'],change_record=['Stopped during '+('verify' if a.verify else 'build')])
        save(dest/'result.json',result)
        print(str(exc),file=sys.stderr)
        return 1

if __name__=='__main__':sys.exit(main())
