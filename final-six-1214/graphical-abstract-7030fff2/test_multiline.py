#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Focused tests for structure-preserving multiline text edits in drawkit.

Uses tiny literal synthetic SVGs only (no fixtures, no files written) so the
behaviour of `replace_text` / `_replace_text` / `edit_svg` can be checked:

  * a single contiguous substring change keeps every tspan's x/y/dy/style and
    leaves the untouched runs, tails and sibling element ids byte-identical;
  * a supplied newline count that matches the tspan count refills each line
    while preserving that line's attributes;
  * mismatched line counts, large multi-line overflows, ambiguous richly-mixed
    content, unknown ids and unsupported element kinds are refused with an
    explicit reason instead of being silently degraded;
  * plain single-line elements keep their original edit behaviour.

Run either with pytest (``py -3 -m pytest test_multiline.py``) or directly
(``py -3 test_multiline.py``).
"""
import os
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "scripts"))

import drawkit  # noqa: E402

# A tiny synthetic SVG: 3 styled sibling tspans (mixed CJK + ASCII) plus a
# second node whose text has no tspans, so single-line support is covered.
SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="240" height="140">
  <g id="layer-nodes">
    <g id="node-A" class="node type-process">
      <rect id="rect-A" x="10" y="10" width="150" height="90" rx="8" fill="#e8f0fe" stroke="#4a5568"/>
      <text id="text-A" x="85" y="34" text-anchor="middle" font-family="Noto Sans CJK SC" font-size="13" fill="#1a202c">
        <tspan x="85" dy="0" fill="#b23b3b" font-weight="bold">第1行 alpha</tspan>
        <tspan x="85" dy="16.25" fill="#1f6f3f" font-style="italic">第2行 beta</tspan>
        <tspan x="85" dy="16.25" data-role="tail">third 第三行</tspan>
      </text>
    </g>
    <g id="node-B" class="node"><text id="text-B" x="30" y="120">sibling name</text></g>
  </g>
</svg>"""

# Identical logical text to SVG but with "beta" -> "BETA".
NEW_FULL = "第1行 alpha第2行 BETAthird 第三行"

RICH = ('<svg xmlns="http://www.w3.org/2000/svg"><text id="rich">'
        '<tspan>A</tspan><tspan>B<b>C</b></tspan></text></svg>')

SIBLING_IDS = ("node-A", "rect-A", "text-A", "node-B", "text-B")


def _parses(svg):
    ET.fromstring(svg)


def test_contiguous_change_preserves_lines():
    out, ok = drawkit.replace_text(SVG, "text-A", NEW_FULL)
    assert ok is True, "a single contiguous change should be applied"
    _parses(out)
    # the changed run changed ...
    assert "BETA" in out and "beta" not in out
    # ... the untouched runs and their text stayed ...
    assert "第1行 alpha" in out and "third 第三行" in out
    # ... every tspan attribute / coordinate / style survived ...
    assert 'fill="#b23b3b" font-weight="bold"' in out
    assert 'fill="#1f6f3f" font-style="italic"' in out
    assert 'data-role="tail"' in out
    assert out.count('x="85"') >= 3
    assert out.count('dy="16.25"') == 2 and 'dy="0"' in out
    assert out.count("<tspan") == 3 and out.count("</tspan>") == 3
    # ... and no sibling id was disturbed.
    for sid in SIBLING_IDS:
        assert ('id="%s"' % sid) in out


def test_newline_count_fit_refills_lines():
    out, ok = drawkit.replace_text(SVG, "text-A", "甲\n乙丙\nD line 第四")
    assert ok is True, "3 lines for 3 tspans should refill"
    _parses(out)
    assert "甲" in out and "乙丙" in out and "D line 第四" in out
    assert "beta" not in out and "alpha" not in out
    # each line keeps its own styling / coordinate attributes
    assert 'fill="#b23b3b" font-weight="bold"' in out
    assert 'fill="#1f6f3f" font-style="italic"' in out
    assert 'data-role="tail"' in out
    assert out.count('dy="16.25"') == 2 and 'dy="0"' in out


def test_refuse_line_count_mismatch():
    out, ok = drawkit.replace_text(SVG, "text-A", "只有\n两行")
    assert ok is False
    assert out == SVG, "a refused edit must not touch the source"
    _, reason = drawkit._replace_text(SVG, "text-A", "只有\n两行")
    assert reason and reason.startswith("impossible-line-count")


def test_refuse_large_multiline_overflow():
    out, ok = drawkit.replace_text(SVG, "text-A", "完全不同的单行内容")
    assert ok is False
    assert out == SVG
    _, reason = drawkit._replace_text(SVG, "text-A", "完全不同的单行内容")
    assert reason and reason.startswith("large-overflow")


def test_refuse_ambiguous_rich_content():
    out, ok = drawkit.replace_text(RICH, "rich", "x")
    assert ok is False
    assert out == RICH
    _, reason = drawkit._replace_text(RICH, "rich", "x")
    assert reason and reason.startswith("ambiguous-rich-content")


def test_refuse_newline_on_plain_element():
    out, ok = drawkit.replace_text(SVG, "text-B", "one\ntwo")
    assert ok is False
    assert out == SVG
    _, reason = drawkit._replace_text(SVG, "text-B", "one\ntwo")
    assert reason and reason.startswith("impossible-line-count")


def test_single_line_support_preserved():
    out, ok = drawkit.replace_text(SVG, "text-B", "renamed sibling")
    assert ok is True
    _parses(out)
    assert "renamed sibling" in out and "sibling name" not in out
    assert 'id="text-A"' in out and 'id="node-A"' in out


def test_missing_and_unsupported_ids():
    out, ok = drawkit.replace_text(SVG, "does-not-exist", "x")
    assert ok is False and out == SVG
    out, ok = drawkit.replace_text(SVG, "rect-A", "x")
    assert ok is False and out == SVG
    _, reason = drawkit._replace_text(SVG, "rect-A", "x")
    assert reason and reason.startswith("unsupported-element")


def test_edit_svg_reports_reasons_and_preserves_ids():
    edits = [{"id": "text-A", "text": NEW_FULL},
             {"id": "text-B", "text": "a\nb"}]
    out, rep = drawkit.edit_svg(SVG, edits)
    _parses(out)
    assert rep["applied"] == ["text-A"]
    assert len(rep["missing"]) == 1
    bad = rep["missing"][0]
    assert bad["id"] == "text-B"
    assert bad["reason"].startswith("impossible-line-count")
    for sid in SIBLING_IDS:
        assert sid in rep["preserved_ids"]
    assert "BETA" in out and "a\nb" not in out


def _run_all():
    tests = [v for k, v in sorted(globals().items())
             if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("ok   %s" % fn.__name__)
    print("all %d tests passed" % len(tests))
    return 0


if __name__ == "__main__":
    sys.exit(_run_all())
