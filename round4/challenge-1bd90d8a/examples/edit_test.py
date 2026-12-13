#!/usr/bin/env python3
"""Local regression test for this chart skill. Synthetic files only, no network.

Two scenarios are exercised through the documented command-line scripts:

1. Source-preserving SVG edit (DELIVERY.md "局部返修").
   A foreign SVG with nested transformed groups is frozen. One plain <text>
   label is edited with scripts/deliver.py, scripts/bindings.py proves the only
   XML change is that authorized text while every other element is byte-for-byte
   equivalent, and scripts/finish.py ties the artifacts to an output_contract.

2. Literal category handling.
   scripts/chart.py draws a categorical axis whose literal categories include
   "NA" and ".", while one numeric y value is missing. The audit must keep both
   literal categories and report the dropped y row.

Run:  py -3 -B examples/edit_test.py [--work PATH]
      --work keeps the generated files under PATH/edit_test for inspection.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"

# Synthetic foreign SVG: nested transformed groups, plain text labels.
ORIGINAL_SVG = """<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="220" height="140" viewBox="0 0 220 140">
  <g id="panel" transform="translate(12 8)"><g transform="scale(1)">
    <rect id="frame" x="0" y="0" width="180" height="110" fill="#F4F6F8" stroke="#9AA7B1"/>
    <path id="axis" d="M22 15 V100 H168 M19 50 H25 M19 100 H25" stroke="#435665" fill="none"/>
    <text id="tick0" x="10" y="103" font-size="8">0</text>
    <text id="tick5" x="10" y="53" font-size="8">5</text>
    <text id="unit" x="4" y="13" font-size="8">min</text>
    <rect id="barA" x="30" y="40" width="36" height="60" fill="#0072B2"/>
    <text id="caption" x="30" y="30" font-family="DejaVu Sans" font-size="11" fill="#1B2733">Visit A</text>
  </g></g>
  <g id="legend" transform="translate(118 18)">
    <rect id="key" x="0" y="0" width="10" height="10" fill="#0072B2"/>
    <text id="keyLabel" x="14" y="9" font-family="DejaVu Sans" font-size="10" fill="#1B2733">Group A</text>
  </g>
</svg>
"""

FAILURES = []


def check(cond, msg):
    if not cond:
        FAILURES.append(msg)
        print("FAIL:", msg)
    return bool(cond)


def put(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def invoke(script, *args, code=None, timeout=180):
    cp = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(SCRIPTS / (script + ".py")), *map(str, args)],
        capture_output=True, encoding="utf-8", timeout=timeout)
    if code is not None:
        check(cp.returncode == code,
              "%s.py exit %d (wanted %d): %s" % (script, cp.returncode, code, (cp.stderr or cp.stdout)[-400:]))
    return cp


def id_signature(path):
    """(id -> (tag, sorted attrs, stripped text)), total element count)."""
    root = ET.parse(str(path)).getroot()
    table = {}
    for el in root.iter():
        if el.get("id"):
            table[el.get("id")] = (el.tag, tuple(sorted(el.attrib.items())), (el.text or "").strip())
    return table, sum(1 for _ in root.iter())


def open_png(path, size):
    from PIL import Image
    with Image.open(path) as im:
        check(im.format == "PNG", "%s is not PNG" % path.name)
        check(im.size == size, "%s pixels %s, expected %s" % (path.name, im.size, size))
        im.verify()


def open_pdf(path, page_pt):
    import fitz
    with fitz.open(str(path)) as doc:
        check(doc.page_count == 1, "%s pages=%d" % (path.name, doc.page_count))
        if doc.page_count == 1:
            r = doc[0].rect
            check(abs(r.width - page_pt[0]) <= 0.6 and abs(r.height - page_pt[1]) <= 0.6,
                  "%s page %.3fx%.3f pt, expected %s" % (path.name, r.width, r.height, page_pt))


def test_svg_edit(run):
    out = run / "svg-out"
    out.mkdir(parents=True, exist_ok=True)
    source = run / "original.svg"
    source.write_text(ORIGINAL_SVG, encoding="utf-8")
    frozen = hashlib.sha256(source.read_bytes()).hexdigest()

    (run/'labels.csv').write_text('id,caption\ncaption,Visit B\n',encoding='utf8')
    (run/'legend.csv').write_text('#0072B2\nGroup A\n',encoding='utf8')
    put(run / "edits.json", [{"id": "caption", "text": "Visit B"}])
    ledger = [
        {"id": "caption", "ref": "labels.csv B2", "text": "Visit B"},
        {"id": "keyLabel", "ref": "legend.csv A2", "text": "Group A"},
        {"id": "barA", "ref": "values.csv C3", "attrs": {"fill": "#0072B2", "height": "60"}},
        {"id": "key", "ref": "legend.csv A1", "attrs": {"fill": "#0072B2"}},
    ]
    (run/'values.csv').write_text('group,unit,value\nGroup A,min,6\n',encoding='utf8')
    ledger[2].update(ref='values.csv record 1',legend_id='key',bar=dict(csv='values.csv',row=1,field='value',
        group_column='group',group='Group A',unit_column='unit',unit='min',zero_y=108,tick_y=58,tick_value=5))
    put(run / "ledger.json", ledger)

    invoke("deliver", source, out, "--stem", "figure", "--edits", run / "edits.json", "--dpi", 300)
    audit_file = out / "figure.audit.json"
    check(audit_file.is_file(), "deliver produced no audit")
    if not audit_file.is_file():
        return
    audit = load(audit_file)
    check(audit["status"] == "ok", "deliver status %s: %s" % (audit["status"], audit["issues"]))
    check(audit["applied_ids"] == ["caption"], "deliver applied %s" % audit["applied_ids"])
    check(audit["sha256"]["input"] == frozen, "deliver did not read the frozen source")

    png, pdf, svg = out / "figure.png", out / "figure.pdf", out / "figure.svg"
    missing_files = [p.name for p in (svg, png, pdf) if not (p.is_file() and p.stat().st_size > 0)]
    check(not missing_files, "deliver missing output files: %s" % missing_files)
    if missing_files:
        return
    width_px, height_px = 220, 140
    open_png(png, (round(width_px * 300 / 96), round(height_px * 300 / 96)))
    open_pdf(pdf, (width_px * 72 / 96, height_px * 72 / 96))

    # Independent exact-element comparison against the frozen original.
    before, before_n = id_signature(source)
    after, after_n = id_signature(svg)
    check(set(before) == set(after), "element id set changed")
    check(before_n == after_n, "element count changed: %d -> %d" % (before_n, after_n))
    for key in before:
        if key == "caption":
            continue
        check(before[key] == after[key], "element %s changed unexpectedly" % key)
    check("caption" in before and before["caption"][2] == "Visit A", "original caption text unexpected")
    check("caption" in after and after["caption"][2] == "Visit B", "caption was not edited to Visit B")
    check(after.get("caption", ("",))[:2] == before.get("caption", ("",))[:2], "caption attributes changed")

    # bindings.py: declared elements, exact text/attrs, and edit scope.
    bind = out / "bindings.json"
    invoke("bindings", svg, run / "ledger.json", bind, "--before", source, "--edits", run / "edits.json")
    check(bind.is_file(), "bindings produced no report")
    if bind.is_file():
        b = load(bind)
        check(b["status"] == "ok", "bindings status %s: %s" % (b["status"], b["issues"]))
        check(all(rec["found"] for rec in b["elements"]), "bindings could not locate a ledger element")
        check(len(b["changes"]) == 1, "expected exactly one change, got %s" % b["changes"])
        if len(b["changes"]) == 1:
            c = b["changes"][0]
            check(c.get("id") == "caption" and c.get("field") == "text",
                  "change is not the authorized caption text: %s" % c)
            check(c.get("before") == "Visit A" and c.get("after") == "Visit B",
                  "unexpected text before/after: %s" % c)

    # finish.py: contract status from the actual output files.
    case = {"case_id": "SYN-EDIT",
            "output_contract": ["case_id", "status", "editable_source", "export_artifact",
                                "content_map", "compliance_checks", "exceptions"]}
    put(run / "case.json", case)
    report = {
        "kind": "drawing",
        "files": {"svg": "figure.svg", "png": "figure.png", "pdf": "figure.pdf",
                  "bindings": "bindings.json", "audit": "figure.audit.json"},
        "fields": {"editable_source": "figure.svg",
                   "export_artifact": {"png": "figure.png", "pdf": "figure.pdf"},
                   "content_map": {"elements": ledger},
                   "compliance_checks": audit.get("dimensions", {}),
                   "exceptions": []},
        "summary": "One authorized label edit on a frozen foreign SVG.",
        "sources": [{"path": "original.svg", "sha256": frozen}],
        "change_record": [{"id": "caption", "before": "Visit A", "after": "Visit B",
                           "scope": "authorized label text"}],
        "uncertainty": [],
        "visual_review": {"scope": "Synthetic structural test only. No visual sign-off."},
        "issues": [],
    }
    put(run / "report.json", report)
    invoke("finish", run / "case.json", run / "report.json", out)
    result_file = out / "result.json"
    check(result_file.is_file(), "finish produced no result.json")
    if result_file.is_file():
        res = load(result_file)
        check(res["status"] == "ok", "result status %s: %s" % (res["status"], res["partial_notes"]))
        check(res.get("case_id") == "SYN-EDIT", "case_id not preserved")
        for field in ("editable_source", "export_artifact", "content_map", "compliance_checks"):
            check(res.get(field) is not None, "contract field %r unresolved" % field)

    check(hashlib.sha256(source.read_bytes()).hexdigest() == frozen, "frozen source SVG was modified")


def test_literal_categories(run):
    out = run / "cat-out"
    out.mkdir(parents=True, exist_ok=True)
    csv_text = "arm,reading\nNA,5\n.,7\nB,\nC,9\n"
    (run / "observations.csv").write_text(csv_text, encoding="utf-8")
    spec = {"csv": "observations.csv", "x": "arm", "x_type": "categorical",
            "xlabel": "Arm", "ylabel": "Reading",
            "series": [{"y": "reading", "label": "Reading"}],
            "kind": "bar", "dpi": 100}
    put(run / "cat-spec.json", spec)
    invoke("chart", run / "cat-spec.json", out)

    audit_file = out / "chart-audit.json"
    check(audit_file.is_file(), "chart produced no audit")
    if not audit_file.is_file():
        return
    ca = load(audit_file)
    if not check(ca["status"] in ("ok", "partial"), "unexpected chart status %s" % ca["status"]):
        return
    check(ca["mapping"]["x_type"] == "categorical", "x_type not categorical: %s" % ca["mapping"]["x_type"])
    check(ca["mapping"]["x_categories"] == ["NA", ".", "B", "C"],
          "literal categories lost or reordered: %s" % ca["mapping"]["x_categories"])
    missing = [e for e in ca["exclusions"] if e["reason"] == "missing_y"]
    check(len(missing) == 1 and missing[0]["row"] == 3,
          "missing numeric y not reported once for row 3: %s" % ca["exclusions"])
    if not ca.get("series"):
        check(False, "chart produced no usable series")
        return
    rows = ca["series"][0]["rows"]
    check([r["x"] for r in rows] == [0.0, 1.0, 3.0], "category positions wrong: %s" % [r["x"] for r in rows])
    check([r["y"] for r in rows] == [5.0, 7.0, 9.0], "kept values wrong: %s" % [r["y"] for r in rows])
    check(ca["status"] == "partial", "a dropped y row should leave the audit partial")
    present = [name for name in ("chart.svg", "chart.png", "chart.pdf") if (out / name).is_file()]
    check(len(present) == 3, "chart missing outputs: %s" % sorted({"chart.svg", "chart.png", "chart.pdf"} - set(present)))
    checks = ca.get("checks", {})
    for key in ("svg_reopen", "svg_text_editable", "pdf_reopen", "png_reopen"):
        check(checks.get(key, {}).get("ok") is True, "chart check %s failed" % key)
    if (out / "chart.png").is_file():
        open_png(out / "chart.png", (640, 420))  # default 6.4 x 4.2 in at dpi 100
    if (out / "chart.pdf").is_file():
        open_pdf(out / "chart.pdf", (6.4 * 72, 4.2 * 72))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, help="retain outputs under PATH/edit_test")
    args = parser.parse_args(argv)

    ctx = None
    if args.work:
        root = args.work.resolve() / "edit_test"
        root.mkdir(parents=True,exist_ok=False)
    else:
        ctx = tempfile.TemporaryDirectory()
        root = Path(ctx.name)

    try:
        test_svg_edit(root)
        test_literal_categories(root)
    except Exception as exc:  # report, do not hide, unexpected engine output
        import traceback
        traceback.print_exc()
        FAILURES.append("unexpected exception: %s" % exc)
    finally:
        if FAILURES:
            print("kept outputs at:", root)
        if ctx is not None and not FAILURES:
            ctx.cleanup()

    if FAILURES:
        print("FAILED (%d checks)" % len(FAILURES))
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
