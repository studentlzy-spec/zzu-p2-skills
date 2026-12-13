"""Editable small comparisons linked to a real source, with readback from chart and workbook."""
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE,XL_LABEL_POSITION
from pptx.util import Pt
from pptx import Presentation
from pptx.dml.color import RGBColor
from math import isfinite
from io import BytesIO

def unpack(table):
    cats=table['labels']; values=[float(x) for x in table['values']]
    if len(cats)!=len(values) or not values or not all(isfinite(v) and v>=0 for v in values):
        raise ValueError('chart needs paired finite nonnegative values')
    if len(set(cats))!=len(values) or not table.get('unit') or not table.get('ref'):
        raise ValueError('supply unique category labels, units and locator')
    return cats,values

def place(slide,box,t):
    cats,values=unpack(t)
    data=CategoryChartData()
    data.categories=cats
    data.add_series(t['unit'],values)
    shape=slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED,*map(int,box),data)
    chart=shape.chart
    chart.has_legend=False
    axis=chart.value_axis
    axis.minimum_scale=0
    axis.maximum_scale=max(values)*1.28 or 1
    axis.has_major_gridlines=False
    axis.tick_labels.font.size=Pt(12)
    chart.category_axis.tick_labels.font.size=Pt(16)
    chart.plots[0].gap_width=65
    chart.plots[0].has_data_labels=True
    labels=chart.plots[0].data_labels
    labels.position=XL_LABEL_POSITION.OUTSIDE_END
    labels.number_format='0.############" '+t['unit'].replace('"','')+'"'
    if all(v.is_integer() for v in values):labels.number_format='0" '+t['unit'].replace('"','')+'"'
    labels.font.size=Pt(16)
    labels.font.bold=True
    if t.get('colors'):
        for pt,c in zip(chart.series[0].points,t['colors']):
            pt.format.fill.solid()
            pt.format.fill.fore_color.rgb=RGBColor.from_string(c.lstrip('#'))
    return shape

def check(deck,plan):
    issues=[];records=[]
    if not any(x.get('chart') for x in plan['slides']):return records,issues
    from openpyxl import load_workbook
    for n,(slide,sp) in enumerate(zip(Presentation(deck).slides,plan['slides']),1):
        t=sp.get('chart')
        if not t:continue
        labels,values=unpack(t)
        if t['ref'] not in sp['evidence'] or not sp.get('caption'):issues.append(f'Page {n}: missing chart source or caption')
        stated=[str(v) for src in sp.get('anchors',[])+sp.get('materials',[]) for v in src.get('values',[])]
        tokens=t.get('value_tokens') or stated
        from decimal import Decimal
        if len(tokens)!=len(values):issues.append(f'Page {n}: one source value token per point')
        for label,num,token in zip(labels,values,tokens):
            try:
                raw=str(token).strip()
                value=raw[:-len(t['unit'])].strip() if raw.endswith(t['unit']) else None
                if token not in stated or not value or Decimal(value)!=Decimal(str(num)):raise ValueError
            except Exception:
                issues.append(f'Page {n}: verify source value and unit for {label}')
        targets=[s.chart for s in slide.shapes if s.has_chart]
        if len(targets)!=1:issues.append(f'Page {n}: expected one native chart'); continue
        ch=targets[0]
        book=load_workbook(BytesIO(ch.part.chart_workbook.xlsx_part.blob),read_only=True,data_only=True)
        data=list(book.active.values)
        book.close()
        stored=[c.label for c in ch.plots[0].categories]
        nums=list(ch.series[0].values)
        if stored!=labels or nums!=values or ch.series[0].name!=t['unit'] or data[0][1]!=t['unit'] or list(zip(labels,values))!=data[1:]:
            issues.append(f'Page {n}: expected values differ from chart or embedded data')
        if ch.value_axis.minimum_scale!=0:issues.append(f'Page {n}: bar origin must be zero')
        records.append(dict(page=n,labels=stored,values=nums,unit=ch.series[0].name,ref=t['ref'],workbook_rows=len(data)-1))
    return records,issues
