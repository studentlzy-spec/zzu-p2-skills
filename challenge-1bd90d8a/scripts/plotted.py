"""Physical data coordinates and actual SVG verification, independent of artist IDs."""
import math, hashlib, json, csv
import xml.etree.ElementTree as ET
from pathlib import Path
import svgcheck

def draw(fig,ax,spec,data,audit,rows,palette):
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    from matplotlib.colors import to_hex
    from matplotlib import font_manager
    from matplotlib.ft2font import FT2Font
    kind=audit['mapping']['kind']
    all_x=sorted({v for series in data for v in series['x']})
    step=min((b-a for a,b in zip(all_x,all_x[1:])),default=1)
    fraction=float(spec.get('bar_width',.76))
    if not 0<fraction<=1:raise ValueError('bar_width must be in (0,1]')
    width=step*fraction/len(data)
    if kind=='bar': audit['mapping']['bar_width']=width
    ax.set_yscale(audit['mapping']['yscale'])
    records,handles,labels,lookups=[],[],[],{}
    obstacles=[]
    for i,series in enumerate(data):
        item=series['spec']
        label=item['label']
        color=to_hex(item.get('color') or palette[i%len(palette)])
        marker=item.get('marker') or ['o','s','^','D','v','P','X'][i%7]
        if item.get('error') or item.get('lower'):
            typ=item.get('error_type') or 'unknown'
            if typ=='unknown':audit['unresolved'].append(label+': interval meaning unspecified')
            label+=' ('+{'ci95':'95% CI'}.get(typ,typ.upper())+')'
        ns={r['raw'].get('n') for r in series['rows']}
        if item.get('n'):
            if any(not str(n or '').strip() for n in ns):audit['unresolved'].append(label+': missing sample size')
            if len(ns)==1: label+=' · n='+str(next(iter(ns)))
            else: label+=' · n varies'
        if label in labels:raise ValueError('ambiguous labels: '+label)
        labels.append(label)
        gids=[]
        records.append(dict(index=i,label=label,y=item['y'],color=color,error=item.get('error'),
            error_type=item.get('error_type'),fields={k:item.get(k) for k in ('y','error','lower','upper','n') if item.get(k)},
            rows=series['rows'],n_points=len(series['rows']),gids=gids))
        if not series['rows']: audit['unresolved'].append(label+': no valid points')
        if kind=='bar' and len(set(series['x']))!=len(series['x']): raise ValueError('duplicate bar categories, do not silently aggregate')
        if kind=='line':
            xx=[];yy=[];prev=None
            for r in series['rows']:
                if prev and r['row']!=prev+1:xx.append(math.nan);yy.append(math.nan)
                xx.append(r['x']);yy.append(r['y']);prev=r['row']
            gid=f'series-{i}-line'
            ax.plot(xx,yy,color=color,lw=float(spec.get('line_pt',1.6)),zorder=2,gid=gid)
            if xx:gids.append(gid)
        for row in series['rows']:
            n=row['row']
            x=row['draw_x']=row['x']+((i-(len(data)-1)/2)*width if kind=='bar' else 0)
            y=row['y']
            gid=row['gid']=f's{i}-r{n}'
            gids.append(gid)
            if kind=='bar':
                ax.bar([x],[y],width=width,color=color,zorder=2)[0].set_gid(gid)
            else:
                ax.plot([x],[y],marker=marker,ms=float(spec.get('marker_pt',5)),mec='white',mew=.55,
                        color=color,linestyle='None',zorder=4,gid=gid)
            lookups[i,n]=row
            if row['bounds'] is not None:
                egid=row['error_gid']=gid+'-interval'
                gids.append(egid)
                ax.plot([x,x],row['bounds'],color='#22334A' if kind=='bar' else color,lw=1.1,
                        marker='_',ms=7,mew=1.1,zorder=3,gid=egid)
            if item.get('n') and len(ns)>1 and row['raw'].get('n'):
                txt=ax.annotate('n='+row['raw']['n'],(x,max(row['bounds'] or [y])),xytext=(0,5),
                                textcoords='offset points',ha='center',fontsize='small',gid=gid+'-sample')
                obstacles.append(txt)
        handles.append(Patch(facecolor=color) if kind=='bar' else
            Line2D([],[],color=color,marker=marker,ls='-' if kind=='line' else 'None'))
    if audit['mapping']['x_type']=='categorical':
        cats=audit['mapping']['x_categories']
        rot=spec.get('rotation',35 if max(map(len,cats))>8 else 0)
        ax.set_xticks(range(len(cats)),cats,rotation=rot,ha='right' if rot else 'center')
    ax.set_xlabel(audit['mapping']['xlabel'])
    ax.set_ylabel(audit['mapping']['ylabel'])
    if spec.get('title'):ax.set_title(spec['title'],loc='left',pad=12,weight='bold')
    ax.grid(axis='y',color='#CFD7DF',linewidth=.6,alpha=.75)
    ax.set_axisbelow(True)
    for side in ('top','right'):ax.spines[side].set_visible(False)
    if kind=='bar':ax.axhline(0,color='#263B48',lw=.7)
    else:ax.margins(x=.065,y=.15 if obstacles else .1)
    if spec.get('ylim'):
        lo,hi=map(float,spec['ylim'])
        if lo>=hi or (kind=='bar' and not lo<=0<=hi) or (audit['mapping']['yscale']=='log' and lo<=0):raise ValueError('invalid ylim for scale or baseline')
        ax.set_ylim(lo,hi)
    if spec.get('xlim'):ax.set_xlim(*map(float,spec['xlim']))
    # Draw only provided comparisons. Coordinates and label are bound to source records.
    audit['comparisons']=[]
    for ix,cmp in enumerate(spec.get('comparisons',[])):
        left,right=[lookups[tuple(cmp[k])] for k in ('left','right')]
        source=cmp['source_row'];field=cmp['column']
        if not 1<=source<=len(rows) or not rows[source-1].get(field,'').strip():raise ValueError('missing supplied comparison label')
        label=rows[source-1][field].strip()
        if cmp.get('label',label)!=label:raise ValueError('comparison differs from supplied cell')
        if not cmp.get('basis'):raise ValueError('record how the source defines this comparison')
        x,X=left['draw_x'],right['draw_x']
        if x==X:raise ValueError('comparison needs two distinct x coordinates')
        scale=ax.get_yaxis().get_transform()
        low,high=map(float,scale.transform(ax.get_ylim()))
        step=(high-low)*.055
        y,Y=map(float,scale.inverted().transform([high+step,high+step*1.38]))
        dest=float(scale.inverted().transform([high+step*3.8])[0])
        if spec.get('ylim'):raise ValueError('place supplied comparisons manually within fixed ylim')
        ax.set_ylim(top=dest)
        gid=f'comparison-{ix}'
        ax.plot([x,x,X,X],[y,Y,Y,y],color='#283849',lw=1,gid=gid)
        obstacles.append(ax.annotate(label,((x+X)/2,Y),xytext=(0,3),textcoords='offset points',ha='center',gid=gid+'-label'))
        audit['comparisons'].append(dict(cmp,gid=gid,display=label,targets=[left['gid'],right['gid']]))
    legend=ax.legend(handles,labels,frameon=False,loc='upper left',bbox_to_anchor=(1.01,1),borderaxespad=0)
    for i,t in enumerate(legend.get_texts()):t.set_gid(f'legend-{i}')
    fig.tight_layout(pad=1.25)
    fig.canvas.draw()
    rd=fig.canvas.get_renderer()
    spans=[]
    if len(handles)>1 and kind=='bar' and len({s['color'] for s in records})<len(handles):
        audit['unresolved'].append('Use distinct bar colors for each series')
    for obj in obstacles+[legend]+list(ax.get_xticklabels())+list(ax.get_yticklabels())+[ax.title,ax.xaxis.label,ax.yaxis.label]:
        box=obj.get_window_extent(rd)
        if box.width<1 or box.height<1:continue
        if box.x0<-.8 or box.y0<-.8 or box.x1>fig.bbox.x1+.8 or box.y1>fig.bbox.y1+.8:
            audit['unresolved'].append('clipped: '+str(obj.get_text() if hasattr(obj,'get_text') else 'legend'))
        if any(box.overlaps(other) for other in spans):audit['unresolved'].append('possible annotation overlap: inspect exported text')
        spans.append(box)
    font=font_manager.findfont(ax.xaxis.label.get_fontproperties())
    audit['label_font']=Path(font).name
    cm=FT2Font(font).get_charmap()
    labels=''.join(t.get_text() for t in fig.findobj() if hasattr(t,'get_text') and callable(t.get_text) and t.__class__.__name__ in ('Text','Annotation'))
    missing=sorted({ch for ch in labels if ord(ch)>127 and ord(ch) not in cm})
    if missing:audit['unresolved'].append('check font coverage: '+''.join(missing))
    return records

def measure(fig,ax,series,kind,audit):
    """Predict in SVG points using the final, post-layout Matplotlib axes."""
    width,height=fig.get_size_inches()*72
    def xy(x,y):
        X,Y=ax.transData.transform((x,y))*72/fig.dpi
        return [float(X),float(height-Y)]
    expect=[]
    audit['canvas_pt']=[float(width),float(height)]
    audit['axis_limits']={'x':list(ax.get_xlim()),'y':list(ax.get_ylim())}
    for group in series:
        for r in group['rows']:
            x,y=r['draw_x'],r['y']
            u,v=xy(x,y)
            target=dict(gid=r['gid'],kind='bar' if kind=='bar' else 'point',x=u,y=v)
            if kind=='bar':
                target['other_y']=xy(x,0)[1]
                target['width']=abs(xy(x+audit['mapping']['bar_width'],y)[0]-u)
            expect.append(target)
            if r['bounds'] is not None:
                lo,hi=r['bounds']
                expect.append(dict(gid=r['error_gid'],kind='error',x=u,y=xy(x,lo)[1],other_y=xy(x,hi)[1]))
            if not ax.get_xlim()[0]<=x<=ax.get_xlim()[1] or any(not ax.get_ylim()[0]<=z<=ax.get_ylim()[1] for z in (r['bounds'] or [y])):
                audit['unresolved'].append(r['gid']+': datum or interval outside axis limits')
    return expect

def verify(out,audit):
    import fitz
    from PIL import Image
    filename=out/'chart.svg'
    geom=svgcheck.audit(filename,audit['geometry_expected'])
    audit['checks']['svg_geometry']=geom
    audit['unresolved'].extend(geom['issues'])
    root=ET.parse(filename).getroot()
    ids={e.get('id'):e for e in root.iter() if e.get('id')}
    source=Path(audit['source']['csv'])
    if hashlib.sha256(source.read_bytes()).hexdigest()!=audit['source']['sha256']:
        audit['unresolved'].append('data changed during plotting')
    with source.open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f,delimiter=audit['spec'].get('delimiter','\t' if source.suffix.lower()=='.tsv' else ',')))
    by_id,by_field={},{}
    for s in audit['series']:
        legend=ids.get('legend-'+str(s['index']))
        if legend is None or ''.join(legend.itertext()).strip()!=s['label']:
            audit['unresolved'].append('legend wording mismatch '+s['label'])
        for r in s['rows']:
            n=r['row']
            fields=dict(x=audit['mapping']['x'],**s['fields'])
            refs={k:rows[n-1][v] for k,v in fields.items()}
            if refs['y']!=r['raw']['y'] or float(refs['y'])!=r['y']:audit['unresolved'].append('source mismatch '+r['gid'])
            original_x=(float(refs['x']) if audit['mapping']['x_type']=='numeric'
                        else audit['mapping']['x_categories'].index(refs['x'].strip()))
            if original_x!=r['x']:audit['unresolved'].append('category or x mismatch '+r['gid'])
            if r['bounds'] is not None:
                interval=[float(refs['lower']),float(refs['upper'])] if 'lower' in refs else [float(refs['y'])+k*float(refs['error']) for k in (-1,1)]
                if interval!=r['bounds']:audit['unresolved'].append('uncertainty mismatch '+r['gid'])
            for gid in [r['gid']]+([r['error_gid']] if r.get('error_gid') else []):
                by_id[gid]=dict(row=n,fields=fields,raw=refs,legend=s['label'],color=s['color'])
                for col in fields.values():by_field.setdefault(f'{col}@{n}',[]).append(gid)
    for cmp in audit['comparisons']:
        field,n=cmp['column'],cmp['source_row']
        value=rows[n-1][field].strip()
        key=cmp['gid']
        if key not in ids or key+'-label' not in ids or ''.join(ids[key+'-label'].itertext()).strip()!=value:
            audit['unresolved'].append('missing comparison or changed label '+key)
        for gid in (key,key+'-label'):
            by_id[gid]=dict(row=n,fields={'comparison':field},raw={'comparison':value},
                            targets=cmp['targets'],basis=cmp['basis'])
            by_field.setdefault(f'{field}@{n}',[]).append(gid)
    audit['lookup']={'by_svg_id':by_id,'by_field_and_record':by_field}
    with fitz.open(out/'chart.pdf') as doc:
        page=doc[0]
        pix=page.get_pixmap(matrix=fitz.Matrix(.8,.8))
        fonts=page.get_fonts()
        proof=dict(pages=len(doc),size_pt=list(page.rect)[2:],blank=pix.is_unicolor,
                   fonts=[dict(name=f[3],embedded=bool(doc.extract_font(f[0])[-1])) for f in fonts if f[0]],
                   searchable=bool(page.get_text().strip()))
        if len(doc)!=1 or proof['blank'] or not proof['searchable']:audit['unresolved'].append('check actual PDF')
        audit['checks']['pdf_render']=proof
    with Image.open(out/'chart.png') as img:
        img.load()
        audit['checks']['png_measurement']=dict(size=img.size,mode=img.mode,dpi=img.info.get('dpi'))
        if any(abs(a-b*(audit['spec'].get('dpi',150)/72))>1 for a,b in zip(img.size,audit['canvas_pt'])):audit['unresolved'].append('PNG dimensions differ from target')
    audit['checks']['data_binding_count']=len(by_id)
