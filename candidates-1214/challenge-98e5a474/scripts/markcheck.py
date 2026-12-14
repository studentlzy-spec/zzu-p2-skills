#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""markcheck.py - independent post-export check of drawkit's rendered SVG.

Verifies visible text-N label content (incl. intentional multi-line wrapping),
node fill, each edge's intended relation/stroke and that drawn arrowhead
terminals exist and align with the actual drawn direction.
"""
import copy, math, os, re, sys
from html import unescape

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
try:
    import drawkit
except Exception:
    drawkit = None

STYLE = getattr(drawkit, "STYLE", {})
FILL = getattr(drawkit, "FILL", {})
TERMINALS = {"arrow", "openarrow", "inhibit", "circle", "diamond"}
_TSPAN = re.compile(r"<tspan[^>]*>(.*?)</tspan>", re.S)
_ATTR = re.compile(r'([A-Za-z:_-]+)="([^"]*)"')
_SHAPE = re.compile(r"<(?:rect|ellipse|circle|polygon)\b[^>]*?\bfill=\"([^\"]*)\"")
_TOKEN = re.compile(r'<path id="edge-([^"]+)"([^>]*)>.*?</path>'
                    r'|<g class="edge-terminal" transform="translate\(([-\d.]+) '
                    r'([-\d.]+)\) rotate\(([-\d.]+)\)">', re.S)


def _between(svg, a, b):
    i = svg.find(a)
    if i < 0:
        return None
    j = svg.find(b, i + len(a))
    return svg[i + len(a):] if j < 0 else svg[i + len(a):j]


def _text_lines(svg, nid):
    m = re.search(r'<text id="text-%s"[^>]*>(.*?)</text>' % re.escape(nid), svg, re.S)
    return None if m is None else [unescape(t).strip() for t in _TSPAN.findall(m.group(1))]


def _norm(lines):
    return " ".join(" ".join(lines).split())


def _expected_lines(spec):
    out = {}
    if drawkit is None:
        return out
    try:
        s = copy.deepcopy(spec)
        drawkit.layout(s)
    except Exception:
        return out
    for n in s.get("nodes", []):
        if isinstance(n, dict) and n.get("id") is not None:
            out[n["id"]] = [str(x).strip() for x in n.get("_lines", [])]
    return out


def audit(spec, svg_text):
    """Return {"issues": [...], "checked": int} for a drawkit-rendered SVG."""
    spec, svg_text = spec or {}, svg_text or ""
    issues, checked = [], 0
    want_lines = _expected_lines(spec)
    for n in spec.get("nodes", []):
        if not (isinstance(n, dict) and n.get("id") is not None):
            continue
        nid, checked = n["id"], checked + 1
        got = _text_lines(svg_text, nid)
        raw = want_lines.get(nid, str(n.get("label", "")).split("\n"))
        want = [x.strip() for x in raw]
        if got is None:
            issues.append("text-%s: node label <text> element is missing" % nid)
        elif _norm(got) != _norm(want):
            issues.append("text-%s: visible label %r != spec label %r"
                          % (nid, _norm(got), _norm(want)))
        elif got != want:
            issues.append("text-%s: intentional multi-line wrapping altered (%d vs %d)"
                          % (nid, len(got), len(want)))
        g = re.search(r'<g id="node-%s"[^>]*>(.*?)</g>' % re.escape(nid), svg_text, re.S)
        want_fill = n.get("fill") or FILL.get(n.get("type", "entity"))
        if g is not None and want_fill:
            checked += 1
            m = _SHAPE.search(g.group(1))
            got_fill = m.group(1).lower() if m else None
            if got_fill != str(want_fill).lower():
                issues.append("node-%s: fill %s != expected %s" % (nid, got_fill, want_fill))
    block = _between(svg_text, 'id="layer-edges"', 'id="layer-nodes"') or ""
    paths, terms, cur = {}, {}, None
    for m in _TOKEN.finditer(block):
        if m.group(1) is not None:
            cur = unescape(m.group(1))
            paths[cur] = dict(_ATTR.findall(m.group(2)))
            terms.setdefault(cur, None)
        elif cur is not None:
            terms[cur] = tuple(map(float,m.group(3,4,5)))
    for e in spec.get("edges", []):
        if not isinstance(e, dict) or e.get("from") is None:
            continue
        if e.get("rel")=="containment" and not spec.get("draw_containment"):continue
        eid = e.get("id") or "%s->%s" % (e.get("from"), e.get("to"))
        rel, attrs = e.get("rel", "association"), paths.get(eid)
        checked += 1
        if attrs is None:
            issues.append("edge-%s: edge path is missing from the SVG" % eid)
            continue
        style = STYLE.get(rel)
        if not style:
            continue
        kind, color, dash = style
        if ("rel-" + str(rel)) not in attrs.get("class", "").split():
            issues.append("edge-%s: class %r does not declare rel-%s"
                          % (eid, attrs.get("class"), rel))
        if str(attrs.get("stroke", "")).lower() != color.lower():
            issues.append("edge-%s: stroke %s != %s for relation %s"
                          % (eid, attrs.get("stroke"), color, rel))
        if (attrs.get("stroke-dasharray") or "") != dash:
            issues.append("edge-%s: stroke-dasharray %s != %s"
                          % (eid, attrs.get("stroke-dasharray"), dash))
        if kind not in TERMINALS and terms.get(eid) is not None:
            issues.append("edge-%s: unexpected terminal" % eid)
        if kind in TERMINALS:
            checked += 1
            rot = terms.get(eid)
            if rot is None:
                issues.append("edge-%s: %s arrowhead terminal missing" % (eid, kind))
                continue
            nums = re.findall(r"-?\d+(?:\.\d+)?", attrs.get("d", ""))
            if len(nums) >= 4:
                p = [float(x) for x in nums[-4:]]
                x,y,rot=rot
                if max(abs(p[2]-x),abs(p[3]-y))>.2:
                    issues.append("edge-%s: terminal detached from endpoint" % eid)
                want = math.degrees(math.atan2(p[3] - p[1], p[2] - p[0]))
                if abs((rot - want + 180) % 360 - 180) > 1.0:
                    issues.append("edge-%s: arrowhead rotate %.1f != drawn direction %.1f"
                                  % (eid, rot, want))
    return {"issues": issues, "checked": checked}
