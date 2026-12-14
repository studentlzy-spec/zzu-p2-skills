#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline functional test for scripts/markcheck.py using real rendering.

Renders fixtures/demo_graph.json with drawkit and audits the produced SVG, then
applies deliberate SVG mutations and asserts each one is reported.
"""
import json
import os
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
sys.path.insert(0, os.path.join(_ROOT, "scripts"))
import drawkit  # noqa: E402
import markcheck  # noqa: E402


def _drop_terminal(svg, eid):
    m = re.search(r'(<path id="edge-%s".*?</path>)\s*(<g class="edge-terminal".*?</g>)'
                  % re.escape(eid), svg, re.S)
    if not m:
        raise AssertionError("no terminal found for edge-%s" % eid)
    return svg[:m.start(2)] + svg[m.end(2):]


def _rotate_terminal(svg, eid, deg):
    m = re.search(r'(<path id="edge-%s".*?</path>.*?rotate\()([-\d.]+)'
                  % re.escape(eid), svg, re.S)
    if not m:
        raise AssertionError("no terminal rotation for edge-%s" % eid)
    return svg[:m.start(2)] + deg + svg[m.end(2):]


def main():
    with open(os.path.join(_ROOT, "fixtures", "demo_graph.json"),
              encoding="utf-8") as fh:
        spec = json.load(fh)
    svg, _info = drawkit.render_svg(spec)

    clean = markcheck.audit(spec, svg)
    checks = {
        "clean_render_has_no_issues": clean["issues"] == [],
        "checked_is_positive_int": isinstance(clean["checked"], int)
        and clean["checked"] > 0,
    }

    rep = markcheck.audit(spec, svg.replace(">Research question:<", ">Altered question:<", 1))
    checks["label_text_mutation_caught"] = any("text-Q" in i for i in rep["issues"])

    rep = markcheck.audit(spec, svg.replace('fill="#eef7ff"', 'fill="#000000"', 1))
    checks["node_fill_mutation_caught"] = any(
        "node-Q" in i and "fill" in i for i in rep["issues"])

    rep = markcheck.audit(spec, svg.replace("rel-causal", "rel-sequence", 1))
    checks["edge_relation_mutation_caught"] = any(
        "edge-E2" in i for i in rep["issues"])

    rep = markcheck.audit(spec, _drop_terminal(svg, "E2"))
    checks["missing_arrowhead_caught"] = any(
        "edge-E2" in i and "terminal missing" in i for i in rep["issues"])

    rep = markcheck.audit(spec, _rotate_terminal(svg, "E2", "45.0"))
    checks["rotated_arrowhead_caught"] = any(
        "edge-E2" in i and "rotate" in i for i in rep["issues"])

    print(json.dumps({"checks": checks, "checked": clean["checked"],
                      "clean_issues": clean["issues"]}, ensure_ascii=False, indent=2))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
