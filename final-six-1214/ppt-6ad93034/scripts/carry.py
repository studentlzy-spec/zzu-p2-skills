"""Preserve a source chart as editable chart XML plus an embedded XLSX."""
import hashlib
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.opc.package import Part
from pptx.oxml.ns import qn
from pptx.parts.chart import ChartPart
CHART_CT = "application/vnd.openxmlformats-officedocument.drawingml.chart+xml"
EMBEDDED_XLSX_TEMPLATE = "/ppt/embeddings/Microsoft_Excel_Worksheet%d.xlsx"
def _embedded_workbook_rel(chart_part):
    """Return the single embedded-workbook relationship of `chart_part`.

    Raises ValueError for linked/external/complex or ambiguous parts so the
    caller can report a clear partial instead of guessing or following links.
    """
    rels = list(chart_part.rels.values())
    external = [r for r in rels if r.is_external]
    if external:
        raise ValueError("chart part has external/linked relationship(s): %s"
                         % ", ".join(sorted({r.reltype for r in external})))
    other = [r for r in rels if r.reltype != RT.PACKAGE]
    if other:
        raise ValueError("chart part has unsupported relationship(s): %s"
                         % ", ".join(sorted({r.reltype for r in other})))
    pkg = [r for r in rels if r.reltype == RT.PACKAGE]
    if len(pkg) != 1:
        raise ValueError("chart part must have exactly one embedded workbook, found %d" % len(pkg))
    return pkg[0]
def copy_chart(slide, package, old_chart, box):
    """Copy native chart `old_chart` into `slide` as a new editable chart part.

    Reuses the original workbook bytes and chart XML, remapping relationship
    IDs onto new package parts. Returns (shape, info); raises ValueError on any
    unsupported part. The source package is never modified.
    """
    part = old_chart.chart.part
    if not isinstance(part, ChartPart):
        raise ValueError("source chart is not backed by a native chart part")
    if part.content_type != CHART_CT:
        raise ValueError("source chart part has unexpected content type %r" % part.content_type)
    wb_rel = _embedded_workbook_rel(part)
    ext = part._element.find(qn("c:externalData"))
    if ext is None:
        raise ValueError("chart XML has no c:externalData element")
    rid = ext.get(qn("r:id"))
    if not rid or rid != wb_rel.rId or wb_rel.is_external:
        raise ValueError("chart externalData does not reference its embedded workbook")
    old_wb = wb_rel.target_part
    if old_wb.content_type!="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" or not old_wb.blob.startswith(b"PK"):
        raise ValueError("source workbook is not an embedded XLSX")
    new_wb = Part.load(package.next_partname(EMBEDDED_XLSX_TEMPLATE),
                       old_wb.content_type, package, old_wb.blob)
    new_chart = ChartPart.load(package.next_partname(ChartPart.partname_template),
                               part.content_type, package, part.blob)
    new_rid = new_chart.relate_to(new_wb, RT.PACKAGE)
    new_ext = new_chart._element.find(qn("c:externalData"))
    if new_ext is None:
        raise ValueError("migrated chart XML lost c:externalData")
    new_ext.set(qn("r:id"), new_rid)
    chart_rid = slide.part.relate_to(new_chart, RT.CHART)
    frame = slide.shapes._add_chart_graphicFrame(chart_rid, int(box[0]), int(box[1]),
                                                 int(box[2]), int(box[3]))
    shape = slide.shapes._shape_factory(frame)
    info = {"source_chart_id": old_chart.shape_id,
            "chart_part": str(new_chart.partname), "workbook_part": str(new_wb.partname),
            "chart_sha256": hashlib.sha256(new_chart.blob).hexdigest(),
            "workbook_sha256": hashlib.sha256(new_wb.blob).hexdigest()}
    return shape, info
