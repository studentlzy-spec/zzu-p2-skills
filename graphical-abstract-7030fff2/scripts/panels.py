#!/usr/bin/env python3
"""panels.py -- one-page editable SVG graphic abstract for neutral documents.

Usage:
    python3 scripts/panels.py plan.json outdir

Reads a JSON plan and writes <outdir>/panels.svg and <outdir>/panels-audit.json.
Standard library only; native SVG 1440x810; all copy stays real, editable text.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from xml.sax.saxutils import escape, quoteattr

TOOL = "panels.py"
VERSION = "1.0"
PAGE_W, PAGE_H = 1440, 810
MARGIN, GAP, PAD, BOTTOM_PAD, LABEL_TOP = 48, 16, 22, 16, 38
CW = PAGE_W - 2 * MARGIN

# vertical bands
QY, QH = 48, 128
MY, MH = 192, 84
FI_Y = 292
BY, BH = 642, 120
FI_BOT = BY - GAP

FONT = ("'Segoe UI','Microsoft YaHei','Noto Sans CJK SC',"
        "'PingFang SC',Arial,Helvetica,sans-serif")

COL = {
    "page": "#f4f6f9", "card": "#ffffff", "line": "#dbe2ea",
    "ink": "#0f172a", "body": "#334155", "muted": "#64748b", "faint": "#94a3b8",
    "accent": "#1d4ed8", "panelbg": "#f8fbff", "panelbd": "#c7dbf5",
    "claimbg": "#eef2ff", "claimbd": "#c7d2fe",
}

STYLE = (
    "text{font-family:" + FONT + ";}"
    ".lbl{fill:#64748b;font-size:13px;font-weight:700;letter-spacing:1px}"
    ".ref{fill:#94a3b8;font-size:12px}"
    ".q{fill:#0f172a;font-size:26px;font-weight:700}"
    ".m{fill:#334155;font-size:20px}"
    ".pt{fill:#0f172a;font-size:19px;font-weight:700}"
    ".pf{fill:#1f2937;font-size:17px}"
    ".pd{fill:#64748b;font-size:15px}"
    ".pv{fill:#1d4ed8;font-size:42px;font-weight:800}"
    ".pu{fill:#1d4ed8;font-size:20px;font-weight:600}"
    ".c{fill:#0f172a;font-size:22px;font-weight:600}"
    ".b{fill:#475569;font-size:16px}"
)


# --------------------------------------------------------------------------- text width / wrapping
def _wide(ch: str) -> bool:
    o = ord(ch)
    return (0x1100 <= o <= 0x115F or 0x2E80 <= o <= 0x303E or 0x3041 <= o <= 0x33FF
            or 0x3400 <= o <= 0x4DBF or 0x4E00 <= o <= 0x9FFF or 0xA000 <= o <= 0xA4CF
            or 0xAC00 <= o <= 0xD7A3 or 0xF900 <= o <= 0xFAFF or 0xFE30 <= o <= 0xFE4F
            or 0xFF00 <= o <= 0xFF60 or 0xFFE0 <= o <= 0xFFE6 or 0x20000 <= o <= 0x3FFFD)


def _cw(ch: str, size: float) -> float:
    if ch == " ":
        return size * 0.30
    return size * (1.0 if _wide(ch) else 0.54)


def _unit_w(s: str, size: float) -> float:
    return sum(_cw(c, size) for c in s)


def _split(u: str, size: float, maxw: float) -> list[str]:
    """Hard-break a single word that cannot fit on its own line."""
    if _unit_w(u, size) <= maxw or len(u) <= 1:
        return [u]
    out, cur = [], ""
    for ch in u:
        if cur and _unit_w(cur + ch, size) > maxw:
            out.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        out.append(cur)
    return out


def wrap(text, size: float, maxw: float) -> list[str]:
    """Greedy wrap; CJK breaks per character, Latin on words, '\\n' forced."""
    lines: list[str] = []
    for para in str(text).split("\n"):
        units: list[str] = []
        buf = ""
        for ch in para:
            if ch.isspace():
                if buf:
                    units.append(buf)
                    buf = ""
            elif _wide(ch):
                if buf:
                    units.append(buf)
                    buf = ""
                units.append(ch)
            else:
                buf += ch
        if buf:
            units.append(buf)
        cur = ""
        for u in units:
            for piece in _split(u, size, maxw):
                if not cur:
                    cur = piece
                elif _unit_w(cur + ("" if (_wide(cur[-1]) or _wide(piece[0])) else " ") + piece,
                             size) <= maxw:
                    cur += ("" if (_wide(cur[-1]) or _wide(piece[0])) else " ") + piece
                else:
                    lines.append(cur)
                    cur = piece
        lines.append(cur)
    return lines


# --------------------------------------------------------------------------- svg primitives
def txt(x, y, s, cls, anchor=None) -> str:
    a = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text x="{x}" y="{y}" class="{cls}"{a}>{escape(str(s))}</text>'


def ref_text(x, y, ref, eid) -> str:
    label = str(ref or "")
    return (f'<text id="{eid}" x="{x}" y="{y}" class="ref" text-anchor="end" '
            f'data-ref={quoteattr(ref or "")}>{escape(label)}</text>')


def card(x, y, w, h, fill, stroke, sw=1, rx=10, dash=None) -> str:
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')


def group(gid, ref, inner) -> str:
    return f'<g id="{gid}" data-ref={quoteattr(ref or "")}>{inner}</g>'


def block(x, top, text, cls, size, maxw):
    """Emit wrapped text lines; return (markup, next_top, line_count)."""
    if text is None or str(text).strip() == "":
        return "", top, 0
    lines = wrap(text, size, maxw)
    lh = size * 1.35
    parts, y = [], top + size * 0.92
    for ln in lines:
        if ln:
            parts.append(f'<text x="{x}" y="{round(y, 1)}" class="{cls}">{escape(ln)}</text>')
        y += lh
    return "".join(parts), top + len(lines) * lh, len(lines)


def fits(next_top, cy, ch) -> bool:
    return next_top <= cy + ch - BOTTOM_PAD


# --------------------------------------------------------------------------- main
def main(argv) -> int:
    if len(argv) != 3:
        sys.stderr.write("usage: python3 scripts/panels.py plan.json outdir\n")
        return 2
    plan_path, outdir = argv[1], argv[2]
    try:
        with open(plan_path, "rb") as fh:
            raw = fh.read()
        plan = json.loads(raw.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(f"error: cannot read plan: {exc}\n")
        return 2
    if not isinstance(plan, dict):
        sys.stderr.write("error: plan must be a JSON object\n")
        return 2

    warnings: list[dict] = []

    def warn(code, message, element=None):
        w = {"code": code, "message": message}
        if element:
            w["element"] = element
        warnings.append(w)

    zh=str(plan.get("language","")).lower().startswith("zh")
    question = plan.get("question")
    method = plan.get("method")
    claim = plan.get("claim")
    boundary = plan.get("boundary")
    refs = plan.get("refs") if isinstance(plan.get("refs"), dict) else {}
    panels = plan.get("panels") if isinstance(plan.get("panels"), list) else []

    for name, val in (("question", question), ("method", method),
                      ("claim", claim), ("boundary", boundary)):
        if val is None or str(val).strip() == "":
            warn("missing_field", f"top-level field {name!r} is empty", f"grp-{name}")

    if not panels:
        warn("no_panels", "plan contains no panels", "panels")
    elif len(panels) > 3:
        warn("panel_count", f"{len(panels)} panels supplied; using the first 3", "panels")
    panels = panels[:3]
    norm = []
    for i, p in enumerate(panels):
        if not isinstance(p, dict):
            warn("bad_id", f"panel {i + 1} is not an object", f"panel[{i}]")
            p = {}
        if not str(p.get("title") or "").strip() or not str(p.get("finding") or "").strip():
            warn("missing_field",f"Panel {i+1} needs a title and a finding")
        norm.append(p)
    panels = norm

    def locator(key):
        r = refs.get(key)
        r = r.strip() if isinstance(r, str) else ""
        if not r:
            warn("missing_locator", f"{key} locator is missing", f"grp-{key}")
        return r

    def panel_locator(i, p, gid):
        r = p.get("ref")
        r = r.strip() if isinstance(r, str) else ""
        if not r:
            warn("missing_locator", f"panel {i + 1} ref is missing", gid)
        return r

    # stable, XML-safe panel ids
    used: set[str] = set()
    panel_keys: list[str] = []
    for i, p in enumerate(panels):
        raw_id = str(p.get("id", "")).strip() if isinstance(p, dict) else ""
        key = re.sub(r"[^A-Za-z0-9_-]", "-", raw_id).strip("-") if raw_id else ""
        if not key or not re.match(r"^[A-Za-z]", key):
            warn("bad_id", f"panel {i + 1} id {raw_id!r} is not a valid element id",
                 f"panel[{i}]")
            key = "p" + (key or str(i + 1))
        base, n = key, 2
        if key in used:
            warn("duplicate_id", f"panel id {raw_id!r} is duplicated", f"panel[{i}]")
        while key in used:
            key = f"{base}-{n}"
            n += 1
        used.add(key)
        panel_keys.append(key)

    svg: list[str] = []
    elements: dict[str, dict] = {}
    svg.append(f'<svg xmlns="http://www.w3.org/2000/svg" id="panels-svg" '
               f'width="{PAGE_W}" height="{PAGE_H}" viewBox="0 0 {PAGE_W} {PAGE_H}">')
    svg.append(f'<rect id="bg" x="0" y="0" width="{PAGE_W}" height="{PAGE_H}" '
               f'fill="{COL["page"]}"/>')
    svg.append(f"<defs><style>{STYLE}</style></defs>")

    def add_group(gid, ref, inner, role):
        svg.append(group(gid, ref, "".join(inner)))
        elements[gid] = {"ref": ref, "role": role}

    def add_locator(eid, ref):
        elements[eid] = {"ref": ref, "role": "locator"}

    # ---- question
    qref = locator("question")
    inner = [card(MARGIN, QY, CW, QH, COL["card"], COL["line"]),
             txt(MARGIN + PAD, QY + 24, ("研究问题" if zh else "QUESTION"), "lbl")]
    inner.append(ref_text(MARGIN + CW - PAD, QY + 24, qref, "locator-question"))
    add_locator("locator-question", qref)
    s, nxt, _ = block(MARGIN + PAD, QY + LABEL_TOP, question, "q", 26, CW - 2 * PAD)
    inner.append(s)
    if not fits(nxt, QY, QH):
        warn("overflow", "question text exceeds its band", "grp-question")
    add_group("grp-question", qref, inner, "question")

    # ---- method
    mref = locator("method")
    inner = [card(MARGIN, MY, CW, MH, COL["card"], COL["line"]),
             txt(MARGIN + PAD, MY + 24, ("方法" if zh else "METHOD"), "lbl")]
    inner.append(ref_text(MARGIN + CW - PAD, MY + 24, mref, "locator-method"))
    add_locator("locator-method", mref)
    s, nxt, _ = block(MARGIN + PAD, MY + LABEL_TOP, method, "m", 20, CW - 2 * PAD)
    inner.append(s)
    if not fits(nxt, MY, MH):
        warn("overflow", "method text exceeds its band", "grp-method")
    add_group("grp-method", mref, inner, "method")

    # ---- findings (panels)
    n = len(panels)
    pw = round((CW - GAP * (n - 1)) / n, 2) if n else CW
    for i, p in enumerate(panels):
        key = panel_keys[i]
        gid = f"grp-panel-{key}"
        pref = panel_locator(i, p, gid)
        if _unit_w(pref,12)>pw-2*PAD-100:warn("overflow","Shorten the on-page locator; keep full source in ledger",gid)
        x = round(MARGIN + i * (pw + GAP), 2)
        inner = [card(x, FI_Y, pw, FI_BOT - FI_Y, COL["panelbg"], COL["panelbd"]),
                 f'<rect x="{x}" y="{FI_Y}" width="4" height="{FI_BOT - FI_Y}" '
                 f'fill="{COL["accent"]}"/>',
                 txt(x + PAD, FI_Y + 24, ("发现" if zh else "FINDING")+(f" {i+1}" if n>1 else ""), "lbl")]
        inner.append(ref_text(x + pw - PAD, FI_Y + 24, pref, f"locator-panel-{key}"))
        add_locator(f"locator-panel-{key}", pref)

        cy = FI_Y + LABEL_TOP
        title = p.get("title")
        if title:
            s, cy, _ = block(x + PAD, cy, title, "pt", 19, pw - 2 * PAD)
            inner.append(s)
        cy += 14

        value = p.get("value")
        unit = p.get("unit")
        if value is not None and str(value).strip() != "":
            v = str(value)
            by = cy + 42 * 0.92
            inner.append(f'<text id="value-{key}" x="{x + PAD}" y="{round(by, 1)}" '
                         f'class="pv">{escape(v)}</text>')
            elements[f"value-{key}"] = {"ref": pref, "role": "value"}
            right = x + PAD + _unit_w(v, 42)
            if unit is not None and str(unit).strip() != "":
                ux = right + 8
                inner.append(f'<text x="{round(ux, 1)}" y="{round(by, 1)}" '
                             f'class="pu">{escape(str(unit))}</text>')
                right = ux + _unit_w(str(unit), 20)
            if right > x + pw - PAD:
                warn("overflow", f"panel {i + 1} value/unit exceeds its card", gid)
            cy += 42 * 1.35 + 6
        elif unit is not None and str(unit).strip() != "":
            warn("unit_without_value", f"panel {i + 1} has a unit but no value", gid)

        if p.get("finding"):
            inner.append(f'<line x1="{x + PAD}" y1="{round(cy, 1)}" '
                         f'x2="{round(x + pw - PAD, 1)}" y2="{round(cy, 1)}" '
                         f'stroke="{COL["line"]}" stroke-width="1"/>')
            cy += 12
            s, cy, _ = block(x + PAD, cy, p.get("finding"), "pf", 17, pw - 2 * PAD)
            inner.append(s)
        if p.get("detail"):
            cy += 10
            s, cy, _ = block(x + PAD, cy, p.get("detail"), "pd", 15, pw - 2 * PAD)
            inner.append(s)

        if not fits(cy, FI_Y, FI_BOT - FI_Y):
            warn("overflow", f"panel {i + 1} content exceeds its card", gid)
        add_group(gid, pref, inner, "panel")

    # ---- claim and boundary
    claim_w = int(CW * 0.63)
    bound_w = CW - claim_w - GAP
    bound_x = MARGIN + claim_w + GAP

    cref = locator("claim")
    inner = [card(MARGIN, BY, claim_w, BH, COL["claimbg"], COL["claimbd"], sw=1.5, rx=12),
             txt(MARGIN + PAD, BY + 24, ("结论" if zh else "CLAIM"), "lbl")]
    inner.append(ref_text(MARGIN + claim_w - PAD, BY + 24, cref, "locator-claim"))
    add_locator("locator-claim", cref)
    s, nxt, _ = block(MARGIN + PAD, BY + LABEL_TOP, claim, "c", 22, claim_w - 2 * PAD)
    inner.append(s)
    if not fits(nxt, BY, BH):
        warn("overflow", "claim text exceeds its card", "grp-claim")
    add_group("grp-claim", cref, inner, "claim")

    bref = locator("boundary")
    inner = [card(bound_x, BY, bound_w, BH, COL["card"], COL["line"], dash="6 4"),
             txt(bound_x + PAD, BY + 24, ("适用边界" if zh else "BOUNDARY"), "lbl")]
    inner.append(ref_text(bound_x + bound_w - PAD, BY + 24, bref, "locator-boundary"))
    add_locator("locator-boundary", bref)
    s, nxt, _ = block(bound_x + PAD, BY + LABEL_TOP, boundary, "b", 16, bound_w - 2 * PAD)
    inner.append(s)
    if not fits(nxt, BY, BH):
        warn("overflow", "boundary text exceeds its card", "grp-boundary")
    add_group("grp-boundary", bref, inner, "boundary")

    svg.append("</svg>")
    # Inline the typographic properties as well, for renderers with limited CSS support.
    from xml.etree import ElementTree as ET
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    doc=ET.fromstring("\n".join(svg))
    styles={cl:dict(v.split(":",1) for v in props.split(";") if v)
            for cl,props in re.findall(r"\.([a-z]+)\{([^}]+)\}",STYLE)}
    for group_node in doc.findall(".//{*}g"):
        gid=group_node.get("id")
        for j,t in enumerate(group_node.findall(".//{*}text"),1):
            if not t.get("id"):t.set("id",gid+"-text-"+str(j))
            t.set("font-family",FONT)
            t.attrib.update(styles.get(t.get("class"),{}))
            elements.setdefault(t.get("id"),dict(ref=group_node.get("data-ref"),role=t.get("class")))
    svg_bytes=ET.tostring(doc,encoding="utf-8",xml_declaration=True)

    in_sha = hashlib.sha256(raw).hexdigest()
    out_sha = hashlib.sha256(svg_bytes).hexdigest()

    try:
        os.makedirs(outdir, exist_ok=True)
        with open(os.path.join(outdir, "panels.svg"), "wb") as fh:
            fh.write(svg_bytes)
        audit = {
            "tool": TOOL,
            "version": VERSION,
            "page": {"width": PAGE_W, "height": PAGE_H},
            "input_sha256": in_sha,
            "output_sha256": out_sha,
            "status": "ok" if not warnings else "partial",
            "panel_count": len(panels),
            "warnings": warnings,
            "elements": elements,
        }
        with open(os.path.join(outdir, "panels-audit.json"), "w", encoding="utf-8") as fh:
            json.dump(audit, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    except OSError as exc:
        sys.stderr.write(f"error: cannot write output: {exc}\n")
        return 2

    if warnings:
        sys.stderr.write(f"partial: {len(warnings)} warning(s); see panels-audit.json\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
