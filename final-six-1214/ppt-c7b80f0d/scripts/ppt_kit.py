#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ppt_kit.py - minimal, text-only python-pptx helper for academic deck skills.

Shared by the four deck packages (paper-to-deck, generation/editing,
evidence-based organization, template/format adaptation). It is deliberately
small and honest about what it cannot do.

What it does:
  * inspect a template's masters / layouts / placeholders (by real types),
  * read theme fonts + slide size straight from the pptx zip,
  * build a NEW deck from a template using the real layouts and placeholders
    (theme font / colour / hierarchy inherited, never force-overwritten),
  * address a layout explicitly by ``master_index`` / ``layout_index`` and a
    placeholder by its real ``idx`` through ``page.slots``,
  * fall back to real text boxes inside template-safe margins (with warnings)
    instead of silently dropping text when a placeholder is missing,
  * keep body / picture / native-table slots non-overlapping when auto-placed,
  * write REAL native PowerPoint speaker notes (notesSlide part),
  * fit a picture into a box without distortion (contain, not stretch),
  * add a native, editable PowerPoint table,
  * diff two decks slide by slide (text + notes),
  * check a per-page evidence map for missing claim / source anchors,
  * check a report-organization plan (audience, duration, slide budget),
  * a clearly-labelled overflow *estimate* (heuristic, not a renderer).

Page spec schema (``build``)::

    {"pages": [{
        "layout": "title|section|content|two_content|title_only",  # legacy kind
        "master_index": 0,          # optional, explicit master
        "layout_index": 1,          # optional, explicit layout on that master
        "slots": {"title": 0, "body": 1, "subtitle": 2},  # real placeholder idx
        "title": "page claim",
        "subtitle": "optional subtitle",
        "bullets": ["support 1", "support 2"],  # or "body"
        "picture": {"path": "fig.png", "box": [l, t, w, h]},  # box optional
        "table": {"headers": ["A", "B"], "rows": [["1", "2"]],
                  "box": [l, t, w, h]},           # box optional
        "notes": "one note" | ["note 1", "note 2"],
        "evidence": {"page": 1, "claim": "...", "source": "Fig.2"}
    }]}

Boxes may be ``[left, top, width, height]`` or a mapping with
``left/top/width/height`` and optional ``unit`` (``"emu"`` or ``"in"``).
Integer values >= 100 are treated as EMU; smaller / float values as inches.
Auto-placed body, picture and table slots are kept inside template-safe
margins and non-overlapping. Explicit boxes are honoured (contained, never
stretched); any collision is reported, not hidden.

Honest limits (see README):
  * it does NOT render, so overflow is an estimate and fonts are not verified
    against LibreOffice output - run LibreOffice/pdf export separately,
  * it does NOT edit charts, SmartArt, equations or embedded OLE,
  * it never sets an explicit font name unless the caller asks, so the theme
    inheritance of an assigned template is preserved,
  * it does not invent scientific content; every page must carry its own
    evidence/source anchor supplied by the caller.

Deps: python-pptx (>=0.6.21). Install on Windows: python3 -m pip install python-pptx
"""

import argparse
import io
import os
import json
import re
import sys
import zipfile

try:
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.enum.shapes import PP_PLACEHOLDER as P
except ImportError:  # pragma: no cover
    sys.stderr.write(
        "ppt_kit requires python-pptx. Install: python3 -m pip install python-pptx\n"
    )
    raise

EMU_PER_IN = 914400

# fallback typography (only used for text boxes we create ourselves)
TITLE_FALLBACK_PT = 28
SUBTITLE_FALLBACK_PT = 20
BODY_FALLBACK_PT = 18

# layout / spacing constants (inches)
SAFE_MARGIN_IN = 0.4
SLOT_GAP_IN = 0.2
TEXT_SPLIT_RATIO = 0.55


# --------------------------------------------------------------------------- #
# inspection
# --------------------------------------------------------------------------- #
def deck_size(prs):
    return {
        "width_emu": int(prs.slide_width),
        "height_emu": int(prs.slide_height),
        "width_in": round(prs.slide_width / EMU_PER_IN, 3),
        "height_in": round(prs.slide_height / EMU_PER_IN, 3),
    }


def theme_fonts(pptx_path):
    """Read major/minor latin fonts from every theme part, via the zip."""
    out = {}
    with zipfile.ZipFile(pptx_path) as z:
        names = sorted(
            n for n in z.namelist()
            if n.startswith("ppt/theme/") and n.endswith(".xml")
        )
        for n in names:
            xml = z.read(n).decode("utf-8", "replace")
            major = re.search(r"<a:majorFont>.*?<a:latin[^>]*typeface=\"([^\"]*)\"", xml, re.S)
            minor = re.search(r"<a:minorFont>.*?<a:latin[^>]*typeface=\"([^\"]*)\"", xml, re.S)
            out[n] = {
                "major": major.group(1) if major else None,
                "minor": minor.group(1) if minor else None,
            }
    return out


def media_names(pptx_path):
    with zipfile.ZipFile(pptx_path) as z:
        return sorted(n for n in z.namelist() if n.startswith("ppt/media/"))


def _ph_row(ph):
    pf = ph.placeholder_format
    return {
        "idx": pf.idx,
        "type": str(pf.type),
        "name": ph.name,
        "has_size": bool(ph.width and ph.height),
    }


def open_template(path):
    """Open a PPTX or a standard POTX while preserving its themes and layouts."""
    if not str(path).lower().endswith(".potx"):
        return Presentation(path)
    buffer = io.BytesIO()
    with zipfile.ZipFile(path) as source, zipfile.ZipFile(buffer, "w") as dest:
        for info in source.infolist():
            data = source.read(info)
            if info.filename == "[Content_Types].xml":
                data = data.replace(
                    b"application/vnd.openxmlformats-officedocument.presentationml.template.main+xml",
                    b"application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml",
                )
            dest.writestr(info, data)
    buffer.seek(0)
    return Presentation(buffer)


def inspect(path):
    """Return a JSON-able description of the template's real structure."""
    prs = open_template(path)
    result = {
        "file": path,
        "size": deck_size(prs),
        "theme_fonts": theme_fonts(path),
        "media": media_names(path),
        "slide_count": len(prs.slides._sldIdLst),
        "masters": [],
    }
    for mi, master in enumerate(prs.slide_masters):
        m = {"index": mi, "layouts": []}
        for li, layout in enumerate(master.slide_layouts):
            m["layouts"].append({
                "index": li,
                "name": layout.name,
                "placeholders": [_ph_row(ph) for ph in layout.placeholders],
            })
        result["masters"].append(m)
    return result


# --------------------------------------------------------------------------- #
# layout / placeholder selection (robust to label wording)
# --------------------------------------------------------------------------- #
def _types(layout_or_slide):
    return [ph.placeholder_format.type for ph in layout_or_slide.placeholders]


def pick_layout(prs, kind="content", master=None):
    """Choose a layout by placeholder *signature*, not by its label text.

    ``master`` optionally restricts / selects the master to search (defaults
    to the presentation's first master). The original two-argument API keeps
    working unchanged.
    """
    layouts = master.slide_layouts if master is not None else prs.slide_layouts
    best, best_score = None, None
    for layout in layouts:
        t = _types(layout)
        has_title = (P.TITLE in t) or (P.CENTER_TITLE in t)
        has_body = (P.BODY in t) or (P.OBJECT in t)
        has_sub = (P.SUBTITLE in t)
        n_body = sum(1 for x in t if x in (P.BODY, P.OBJECT))
        if kind == "title":
            score = (P.CENTER_TITLE in t, has_sub, has_title and not has_body)
        elif kind == "section":
            score = (has_title and not has_body, P.CENTER_TITLE in t, has_sub)
        elif kind == "title_only":
            score = (has_title and not has_body and not has_sub, has_title)
        elif kind == "two_content":
            score = (n_body >= 2, has_title and has_body)
        else:  # content
            score = (has_title and has_body and not has_sub, has_body)
        if best is None or score > best_score:
            best, best_score = layout, score
    return best


def _first_ph(slide, names):
    wanted = [getattr(P, n) for n in names]
    for ph in slide.placeholders:
        if ph.placeholder_format.type in wanted:
            return ph
    return None


def _as_int(value):
    try:
        if isinstance(value, bool):
            return None
        return int(value)
    except (TypeError, ValueError):
        return None


def _ph_by_idx(slide, idx):
    for ph in slide.placeholders:
        if ph.placeholder_format.idx == idx:
            return ph
    return None


def _slot_ph(slide, page, key, fallback_types, warnings, page_no):
    """Resolve a page slot. Explicit ``slots[key]`` wins; invalid -> None."""
    slots = page.get("slots")
    if slots is not None and not isinstance(slots, dict):
        warnings.append("page %d: slots must be an object; ignored" % page_no)
        slots = None
    if slots and key in slots:
        idx = _as_int(slots.get(key))
        if idx is None:
            warnings.append(
                "page %d: slots.%s is not an integer placeholder idx; "
                "using fallback text box" % (page_no, key)
            )
            return None
        ph = _ph_by_idx(slide, idx)
        if ph is not None and ph.has_text_frame and ph.placeholder_format.type in [getattr(P,n) for n in fallback_types]:
            return ph
        warnings.append(
            "page %d: slots.%s placeholder idx %d not found on this layout; "
            "using fallback text box" % (page_no, key, idx)
        )
        return None
    return _first_ph(slide, fallback_types)


# --------------------------------------------------------------------------- #
# text / notes / pictures
# --------------------------------------------------------------------------- #
def _fill_text_frame(tf, text, font_size=None, bold=None, font_name=None):
    if isinstance(text, str):
        lines = [text]
    else:
        lines = [str(x) for x in (text or [])]
    if not lines:
        lines = [""]
    tf.word_wrap = True
    tf.text = lines[0]
    for line in lines[1:]:
        tf.add_paragraph().text = line
    if font_size or bold is not None or font_name:
        for para in tf.paragraphs:
            for run in para.runs:
                if font_size:
                    run.font.size = Pt(font_size)
                if bold is not None:
                    run.font.bold = bold
                if font_name:  # explicit override only on request
                    run.font.name = font_name
    return tf


def fill_placeholder(ph, text, font_size=None, bold=None, font_name=None):
    """Set placeholder text. Theme font is preserved unless font_name given."""
    _fill_text_frame(ph.text_frame, text, font_size=font_size, bold=bold,
                     font_name=font_name)
    return ph


def _add_textbox(slide, box, text, font_size=None, bold=None, font_name=None):
    """Add a real text box. Used when a requested placeholder is missing."""
    tb = slide.shapes.add_textbox(
        int(box[0]), int(box[1]), int(box[2]), int(box[3])
    )
    _fill_text_frame(tb.text_frame, text, font_size=font_size, bold=bold,
                     font_name=font_name)
    return tb


def set_notes(slide, notes):
    """Create a real native notesSlide with speaker notes (multi-line safe)."""
    if isinstance(notes, str):
        parts = [notes]
    else:
        parts = [str(n) for n in (notes or []) if n is not None and str(n) != ""]
    slide.notes_slide.notes_text_frame.text = "\n".join(parts)
    return slide


def contain_picture(slide, image_path, box, center=True):
    """Add a picture contained inside box=(left,top,w,h) EMU, no distortion."""
    left, top, w, h = box
    pic = slide.shapes.add_picture(image_path, left, top, width=int(w))
    if pic.height > h:
        pic._element.getparent().remove(pic._element)
        pic = slide.shapes.add_picture(image_path, left, top, height=int(h))
    if center:
        pic.left = int(left + (w - pic.width) / 2)
        pic.top = int(top + (h - pic.height) / 2)
    return pic


def add_native_table(slide, headers, rows, box):
    """Add a real, editable PowerPoint table into ``box`` (EMU)."""
    headers = [str(h) for h in (headers or [])]
    rows = [[str(c) for c in (r if isinstance(r, (list, tuple)) else [r])]
            for r in (rows or [])]
    ncols = max([len(headers)] + [len(r) for r in rows] + [1])
    header_rows = 1 if headers else 0
    nrows = header_rows + len(rows)
    if nrows == 0:
        return None
    shape = slide.shapes.add_table(
        nrows, ncols, int(box[0]), int(box[1]), int(box[2]), int(box[3])
    )
    table = shape.table
    try:
        table.first_row = bool(headers)
    except Exception:
        pass
    r0 = 0
    if headers:
        for c in range(ncols):
            cell = table.cell(0, c)
            cell.text = headers[c] if c < len(headers) else ""
            for para in cell.text_frame.paragraphs:
                for run in para.runs:
                    run.font.bold = True
        r0 = 1
    for ri, row in enumerate(rows):
        for c in range(ncols):
            table.cell(r0 + ri, c).text = row[c] if c < len(row) else ""
    try:
        each = max(1, int(box[2] / ncols))
        for c in range(ncols):
            table.columns[c].width = each
    except Exception:
        pass
    return shape


# --------------------------------------------------------------------------- #
# geometry helpers (EMU boxes)
# --------------------------------------------------------------------------- #
def _inch(value):
    return int(round(float(value) * EMU_PER_IN))


def _to_emu_num(value, unit=None):
    if isinstance(value, str):
        match = re.match(r"^(-?\d+(?:\.\d+)?)\s*(emu|in|cm|pt)?$",
                         value.strip().lower())
        if not match:
            return None
        value = float(match.group(1))
        if unit is None and match.group(2):
            unit = match.group(2)
    else:
        try:
            value = float(value)
        except (TypeError, ValueError):
            return None
    if unit == "emu":
        return int(round(value))
    if unit == "in":
        return int(round(value * EMU_PER_IN))
    if unit == "cm":
        return int(round(value * EMU_PER_IN / 2.54))
    if unit == "pt":
        return int(round(value * EMU_PER_IN / 72.0))
    # heuristic: slide-scale inches are small floats; raw EMU are large ints
    if abs(value) >= 100:
        return int(round(value))
    return int(round(value * EMU_PER_IN))


def _coerce_box(box):
    """Accept [l,t,w,h] or a mapping; return an EMU tuple or None."""
    if box is None:
        return None
    unit = None
    if isinstance(box, dict):
        unit = box.get("unit")
        left = box.get("left", box.get("x", box.get("l")))
        top = box.get("top", box.get("y", box.get("t")))
        width = box.get("width", box.get("w"))
        height = box.get("height", box.get("h"))
        if None in (left, top, width, height):
            return None
        values = (left, top, width, height)
    elif isinstance(box, (list, tuple)) and len(box) == 4:
        values = box
    else:
        return None
    emu = tuple(_to_emu_num(v, unit) for v in values)
    if any(v is None for v in emu):
        return None
    left, top, width, height = emu
    if width <= 0 or height <= 0:
        return None
    return (int(left), int(top), int(width), int(height))


def _box_right(box):
    return box[0] + box[2]


def _box_bottom(box):
    return box[1] + box[3]


def _rects_overlap(a, b, pad=0):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return not (
        ax + aw <= bx + pad or bx + bw <= ax + pad or
        ay + ah <= by + pad or by + bh <= ay + pad
    )


def _shape_box(shape):
    if shape is None:
        return None
    try:
        if shape.width and shape.height:
            return (int(shape.left), int(shape.top),
                    int(shape.width), int(shape.height))
    except Exception:
        pass
    return None


def _set_shape_box(shape, box):
    shape.left = int(box[0])
    shape.top = int(box[1])
    shape.width = int(box[2])
    shape.height = int(box[3])


def _clamp_box(box, bounds):
    left, top, width, height = box
    bl, bt, bw, bh = bounds
    right = min(_box_right(box), bl + bw)
    bottom = min(_box_bottom(box), bt + bh)
    left = max(left, bl)
    top = max(top, bt)
    return (int(left), int(top),
            int(max(1, right - left)), int(max(1, bottom - top)))


def _safe_area(prs):
    """Template-safe area: the slide inset by a readable, bounded margin."""
    width = int(prs.slide_width)
    height = int(prs.slide_height)
    mx = max(_inch(SAFE_MARGIN_IN), int(width * 0.05))
    my = max(_inch(SAFE_MARGIN_IN), int(height * 0.05))
    mx = min(mx, int(width * 0.12))
    my = min(my, int(height * 0.12))
    left, top = mx, my
    w, h = width - 2 * mx, height - 2 * my
    if w <= 0 or h <= 0:
        return (0, 0, width, height)
    return (left, top, w, h)


def _split_left_right(content, ratio=TEXT_SPLIT_RATIO, gap=None):
    """Split a content box into a text region and a visual region."""
    left, top, width, height = content
    if gap is None:
        gap = _inch(SLOT_GAP_IN)
    gap = min(int(gap), max(1, width // 5))
    text_w = int(width * ratio)
    visual_w = width - text_w - gap
    if visual_w < _inch(1.0):
        # narrow content: stack text above the visual instead
        half = max(1, int((height - gap) / 2))
        return ((left, top, width, half),
                (left, top + half + gap, width, max(1, height - half - gap)))
    return ((left, top, text_w, height),
            (left + text_w + gap, top, visual_w, height))


def _split_top_bottom(content, ratio=0.5, gap=None):
    """Split a content box into a top text region and a bottom visual region."""
    left, top, width, height = content
    if gap is None:
        gap = _inch(SLOT_GAP_IN)
    gap = min(int(gap), max(1, height // 5))
    top_h = int(height * ratio)
    bottom_h = height - top_h - gap
    if bottom_h < _inch(0.8):
        bottom_h = max(1, int(_inch(0.8)))
        top_h = max(1, height - bottom_h - gap)
    return ((left, top, width, top_h),
            (left, top + top_h + gap, width, max(1, bottom_h)))


def _stack_boxes(region, count, gap=None):
    """Split a region into ``count`` stacked boxes with a gap."""
    left, top, width, height = region
    if count <= 0:
        return []
    if gap is None:
        gap = _inch(SLOT_GAP_IN)
    total_gap = int(gap) * (count - 1)
    if total_gap >= height:
        gap = 0
        total_gap = 0
    each = max(1, int((height - total_gap) / count))
    return [(left, int(top + i * (each + gap)), width, each)
            for i in range(count)]


def _free_text_box(content, occupied, gap=None):
    """Largest text region inside ``content`` that avoids ``occupied`` boxes."""
    if gap is None:
        gap = _inch(SLOT_GAP_IN)
    if not occupied:
        return content
    used = [b for b in occupied if b and _rects_overlap(b, content)]
    if not used:
        return content
    left = min(b[0] for b in used)
    right = max(_box_right(b) for b in used)
    top = min(b[1] for b in used)
    bottom = max(_box_bottom(b) for b in used)
    cl, ct, cw, ch = content
    left_space = left - cl - gap
    right_space = _box_right(content) - right - gap
    if left_space >= right_space and left_space > 0:
        return (cl, ct, int(left_space), ch)
    if right_space > 0:
        return (int(right + gap), ct, int(right_space), ch)
    top_space = top - ct - gap
    bottom_space = _box_bottom(content) - bottom - gap
    if top_space >= bottom_space and top_space > 0:
        return (cl, ct, cw, int(top_space))
    if bottom_space > 0:
        return (cl, int(bottom + gap), cw, int(bottom_space))
    return content


# --------------------------------------------------------------------------- #
# build a new deck from a template + page spec
# --------------------------------------------------------------------------- #
def _resolve_layout(prs, page, warnings, page_no):
    """Resolve explicit master/layout indices, else signature-based kind."""
    masters = list(prs.slide_masters)
    if not masters:
        return None, page.get("layout", "content")
    master_index = _as_int(page.get("master_index", 0))
    if master_index is None or master_index < 0 or master_index >= len(masters):
        warnings.append(
            "page %d: master_index %r out of range; using master 0"
            % (page_no, page.get("master_index"))
        )
        master_index = 0
    master = masters[master_index]

    layout_index = page.get("layout_index")
    if layout_index is not None:
        idx = _as_int(layout_index)
        if idx is not None and 0 <= idx < len(master.slide_layouts):
            return master.slide_layouts[idx], "layout_index=%d" % idx
        warnings.append(
            "page %d: layout_index %r invalid for master %d; "
            "falling back to layout kind %r"
            % (page_no, layout_index, master_index,
               page.get("layout", "content"))
        )

    kind = page.get("layout", "content")
    return pick_layout(prs, kind, master=master), kind


def _norm_table_spec(table):
    """Return (headers, rows) as lists of strings from a tolerant spec."""
    if isinstance(table, list):
        all_rows = [[str(c) for c in (r if isinstance(r, (list, tuple)) else [r])]
                    for r in table]
        if not all_rows:
            return [], []
        return all_rows[0], all_rows[1:]
    if not isinstance(table, dict):
        return [], []
    headers = table.get("headers") or []
    if isinstance(headers, str):
        headers = [headers]
    headers = [str(h) for h in headers]
    raw_rows = table.get("rows") or []
    rows = [[str(c) for c in (r if isinstance(r, (list, tuple)) else [r])]
            for r in raw_rows]
    return headers, rows


def _collect_visuals(page, spec_dir, warnings, page_no):
    """Normalise page.picture / page.table into visual placement records."""
    visuals = []

    picture = page.get("picture")
    if picture:
        if isinstance(picture, str):
            picture = {"path": picture}
        if isinstance(picture, dict):
            path = picture.get("path")
            box = None
            if picture.get("box") is not None:
                box = _coerce_box(picture.get("box"))
                if box is None:
                    warnings.append(
                        "page %d: invalid picture.box; auto-placing" % page_no
                    )
            if path:
                resolved = path
                if spec_dir and not os.path.isabs(resolved):
                    resolved = os.path.join(spec_dir, resolved)
                if os.path.isfile(resolved):
                    visuals.append(
                        {"type": "picture", "path": resolved, "box": box}
                    )
                else:
                    warnings.append(
                        "page %d: picture not found: %s; skipped"
                        % (page_no, resolved)
                    )
            else:
                warnings.append("page %d: picture has no path; skipped" % page_no)
        else:
            warnings.append("page %d: picture must be a path or object; skipped"
                            % page_no)

    table = page.get("table")
    if table:
        box = None
        if isinstance(table, dict) and table.get("box") is not None:
            box = _coerce_box(table.get("box"))
            if box is None:
                warnings.append(
                    "page %d: invalid table.box; auto-placing" % page_no
                )
        headers, rows = _norm_table_spec(table)
        if headers or rows:
            visuals.append(
                {"type": "table", "headers": headers, "rows": rows, "box": box}
            )
        else:
            warnings.append(
                "page %d: table has no headers or rows; skipped" % page_no
            )

    return visuals


def build(template_path, spec, out_path, spec_dir=None):
    """Build a new deck. spec = {"pages":[{...}, ...]} (see module docstring).

    The API, CLI and python-pptx/template handling are unchanged. Pages may
    select a layout via ``master_index`` / ``layout_index`` and placeholders
    via ``slots`` (real idx). Missing placeholders produce real fallback text
    boxes inside template-safe margins plus a warning, never a silent drop.
    """
    prs = open_template(template_path)
    # A template can contain sample pages. Preserve all layouts and masters,
    # but populate only the slides requested by the current assignment.
    for donor in list(prs.slides._sldIdLst):
        prs.part.drop_rel(donor.rId)
        prs.slides._sldIdLst.remove(donor)

    log = {"template": template_path, "out": out_path,
           "pages": [], "warnings": []}
    safe = _safe_area(prs)
    gap = _inch(SLOT_GAP_IN)
    slide_bounds = (0, 0, int(prs.slide_width), int(prs.slide_height))

    for i, page in enumerate(spec.get("pages", [])):
        page_no = i + 1
        page_warnings = []
        slot_keys=page.get('slots') or {}
        if isinstance(slot_keys,dict) and len(set(slot_keys.values()))<len(slot_keys):
            raise ValueError(f"Slide {page_no} cannot map two roles to one placeholder")
        filled = []

        layout, kind = _resolve_layout(prs, page, page_warnings, page_no)
        if layout is None:
            layout = prs.slide_layouts[0]
            page_warnings.append(
                "page %d: no layout resolved; using layout 0" % page_no
            )
        slide = prs.slides.add_slide(layout)

        # ---- title ------------------------------------------------------- #
        title_box = None
        title_text = page.get("title")
        if title_text is not None:
            title_ph = _slot_ph(slide, page, "title",
                                ("TITLE", "CENTER_TITLE"),
                                page_warnings, page_no)
            if title_ph is not None:
                fill_placeholder(title_ph, title_text,
                                 font_size=page.get("title_size"))
                title_box = _shape_box(title_ph)
                if title_box is None:  # layout-only placeholder with no xfrm
                    title_box = (safe[0], safe[1], safe[2],
                                 min(_inch(0.9),
                                     max(_inch(0.5), int(safe[3] * 0.2))))
                filled.append("title")
            else:
                box = (safe[0], safe[1], safe[2],
                       min(_inch(0.9), max(_inch(0.5), int(safe[3] * 0.2))))
                _add_textbox(
                    slide, box, title_text,
                    font_size=page.get("title_size") or TITLE_FALLBACK_PT,
                    bold=True,
                )
                title_box = box
                filled.append("title(fallback textbox)")
                page_warnings.append(
                    "page %d: title placeholder missing; inserted fallback "
                    "text box inside safe margins" % page_no
                )

        # ---- subtitle ---------------------------------------------------- #
        subtitle_box = None
        subtitle_text = page.get("subtitle")
        if subtitle_text is not None:
            sub_ph = _slot_ph(slide, page, "subtitle", ("SUBTITLE",),
                             page_warnings, page_no)
            if sub_ph is not None:
                fill_placeholder(sub_ph, subtitle_text)
                subtitle_box = _shape_box(sub_ph)
                if subtitle_box is None:
                    subtitle_box = (
                        safe[0],
                        _box_bottom(title_box) + gap if title_box else safe[1],
                        safe[2],
                        min(_inch(0.6),
                            max(_inch(0.35), int(safe[3] * 0.12))),
                    )
                filled.append("subtitle")
            else:
                top = _box_bottom(title_box) + gap if title_box else safe[1]
                box = (safe[0], top, safe[2],
                       min(_inch(0.6), max(_inch(0.35), int(safe[3] * 0.12))))
                _add_textbox(slide, box, subtitle_text,
                             font_size=SUBTITLE_FALLBACK_PT)
                subtitle_box = box
                filled.append("subtitle(fallback textbox)")
                page_warnings.append(
                    "page %d: subtitle placeholder missing; inserted fallback "
                    "text box inside safe margins" % page_no
                )

        # ---- content region ---------------------------------------------- #
        content_top = safe[1]
        for box in (title_box, subtitle_box):
            if box:
                content_top = max(content_top, _box_bottom(box) + gap)
        content_top = min(content_top, _box_bottom(safe))
        safe_content = (safe[0], content_top, safe[2],
                        max(1, _box_bottom(safe) - content_top))

        body_text = page.get("bullets")
        if body_text is None:
            body_text = page.get("body")
        body_ph = None
        if body_text is not None:
            body_ph = _slot_ph(slide, page, "body", ("BODY", "OBJECT"),
                               page_warnings, page_no)

        content_ph = body_ph or _first_ph(slide, ("BODY", "OBJECT"))
        content_template = _shape_box(content_ph)
        if content_template:
            content = _clamp_box(content_template, safe_content)
            if content[2] < _inch(1.0) or content[3] < _inch(0.5):
                content = safe_content
        else:
            content = safe_content

        # ---- visuals: resolve explicit boxes, auto-place the rest -------- #
        visuals = _collect_visuals(page, spec_dir, page_warnings, page_no)
        explicit_boxes = []
        for visual in visuals:
            if visual.get("box"):
                visual["box"] = _clamp_box(visual["box"], slide_bounds)
                explicit_boxes.append(visual["box"])

        auto_visuals = [v for v in visuals if not v.get("box")]
        if auto_visuals:
            if body_text is not None:
                # A wide original panel is illegible in half a column.
                wide=False
                if len(auto_visuals)==1 and auto_visuals[0]['type']=='picture':
                    from PIL import Image
                    with Image.open(auto_visuals[0]['path']) as im:wide=im.width>=1.42*im.height
                if wide or {v["type"] for v in auto_visuals} == {"table"}:
                    rows=[body_text] if isinstance(body_text,str) else body_text
                    import math
                    line_count=sum(max(1,math.ceil(len(str(v))/44)) for v in rows)
                    portion=min(.60,max(.22,line_count*.115+.06))
                    _, auto_region = _split_top_bottom(content, ratio=portion, gap=gap)
                else:
                    _, auto_region = _split_left_right(content, gap=gap)
            else:
                auto_region = content
            if explicit_boxes:
                candidate = _free_text_box(auto_region, explicit_boxes, gap)
                if candidate[2] > _inch(1.0) and candidate[3] > _inch(0.5):
                    auto_region = candidate
            for visual, box in zip(auto_visuals,
                                   _stack_boxes(auto_region,
                                                len(auto_visuals), gap)):
                visual["box"] = box

        # ---- body text slot --------------------------------------------- #
        text_box = None
        if body_text is not None:
            if visuals:
                visual_boxes = [v["box"] for v in visuals if v.get("box")]
                text_box = _free_text_box(content, visual_boxes, gap)
                if text_box[2] < _inch(1.2) or text_box[3] < _inch(0.6):
                    page_warnings.append(
                        "page %d: limited room for body text beside visuals; "
                        "check the rendered slide" % page_no
                    )
                if body_ph is not None:
                    _set_shape_box(body_ph, text_box)
                    fill_placeholder(body_ph, body_text)
                    filled.append("body")
                else:
                    _add_textbox(slide, text_box, body_text,
                                 font_size=BODY_FALLBACK_PT)
                    filled.append("body(fallback textbox)")
                    page_warnings.append(
                        "page %d: body placeholder missing; inserted fallback "
                        "text box inside safe margins" % page_no
                    )
            else:
                if body_ph is not None:
                    fill_placeholder(body_ph, body_text)
                    text_box = _shape_box(body_ph)
                    filled.append("body")
                else:
                    _add_textbox(slide, content, body_text,
                                 font_size=BODY_FALLBACK_PT)
                    text_box = content
                    filled.append("body(fallback textbox)")
                    page_warnings.append(
                        "page %d: body placeholder missing; inserted fallback "
                        "text box inside safe margins" % page_no
                    )

        # ---- place visuals ---------------------------------------------- #
        for visual in visuals:
            try:
                if visual["type"] == "picture":
                    contain_picture(slide, visual["path"], visual["box"])
                    filled.append("picture")
                elif visual["type"] == "table":
                    add_native_table(slide, visual["headers"], visual["rows"],
                                     visual["box"])
                    filled.append("table")
            except Exception as exc:  # keep going, report loudly
                page_warnings.append(
                    "page %d: %s could not be added: %s"
                    % (page_no, visual["type"], exc)
                )

        # ---- collision checks (auto slots should already be disjoint) ---- #
        for a in range(len(visuals)):
            for b in range(a + 1, len(visuals)):
                if _rects_overlap(visuals[a]["box"], visuals[b]["box"]):
                    page_warnings.append(
                        "page %d: visual slots overlap; check explicit box"
                        % page_no
                    )
                    break
        if text_box and visuals:
            for visual in visuals:
                if _rects_overlap(text_box, visual["box"]):
                    page_warnings.append(
                        "page %d: text slot overlaps a visual slot; "
                        "check explicit box / template layout" % page_no
                    )
                    break

        # ---- notes ------------------------------------------------------- #
        if page.get("notes"):
            set_notes(slide, page["notes"])
            filled.append("notes")

        log["pages"].append({
            "slide": page_no,
            "kind": kind,
            "layout": layout.name, "layout_part":str(layout.part.partname), "master_part":str(layout.slide_master.part.partname),
            "filled": filled,
            "evidence": page.get("evidence"),
            "overflow_estimate": estimate_overflow(slide),
        })
        if page_warnings:
            log["warnings"].extend(page_warnings)

    prs.save(out_path)
    return log


# --------------------------------------------------------------------------- #
# verification helpers
# --------------------------------------------------------------------------- #
def _slide_texts(prs):
    out = []
    for slide in prs.slides:
        texts = []
        for sh in slide.shapes:
            if sh.has_text_frame and sh.text_frame.text.strip():
                texts.append(sh.text_frame.text)
        notes = ""
        if slide.has_notes_slide:
            notes = slide.notes_slide.notes_text_frame.text
        out.append({"texts": texts, "notes": notes})
    return out


def diff_decks(path_a, path_b):
    ta = _slide_texts(Presentation(path_a))
    tb = _slide_texts(Presentation(path_b))
    changes = []
    for i in range(max(len(ta), len(tb))):
        x = ta[i] if i < len(ta) else None
        y = tb[i] if i < len(tb) else None
        if x is None:
            changes.append({"slide": i + 1, "change": "added"})
        elif y is None:
            changes.append({"slide": i + 1, "change": "removed"})
        elif x != y:
            changes.append({"slide": i + 1, "change": "modified",
                            "before": x, "after": y})
    return {"slides_a": len(ta), "slides_b": len(tb), "changes": changes}


def check_evidence_map(evidence):
    """evidence = {"pages":[{"page":n,"claim":str,"source":str,...}]}"""
    problems = []
    pages = evidence.get("pages", []) if isinstance(evidence, dict) else []
    for p in pages:
        if not (p.get("claim") or "").strip():
            problems.append({"page": p.get("page"), "issue": "missing_claim"})
        if not (p.get("source") or "").strip():
            problems.append({"page": p.get("page"), "issue": "missing_source"})
    return {"pages": len(pages), "problems": problems, "ok": not problems}


def check_plan(plan):
    """Validate an audience/time/budget organization plan."""
    problems = []
    for key in ("audience", "duration_min", "slide_count"):
        if not plan.get(key):
            problems.append({"issue": "missing_%s" % key})
    pages = plan.get("pages", [])
    if plan.get("slide_count") and len(pages) and len(pages) > plan["slide_count"]:
        problems.append({"issue": "page_overflow",
                         "declared": plan["slide_count"], "actual": len(pages)})
    for p in pages:
        if not (p.get("claim") or "").strip():
            problems.append({"page": p.get("page"), "issue": "missing_claim"})
    return {"ok": not problems, "problems": problems}


def verify_preservation(source_path, out_path):
    """Check that theme fonts, slide size and media of a source deck survive."""
    fs, fo = theme_fonts(source_path), theme_fonts(out_path)
    ps, po = Presentation(source_path), Presentation(out_path)
    return {
        "theme_fonts_equal": fs == fo,
        "source_theme_fonts": fs,
        "out_theme_fonts": fo,
        "slide_size_equal": deck_size(ps) == deck_size(po),
        "media_source": media_names(source_path),
        "media_out": media_names(out_path),
        "source_slide_count": len(ps.slides._sldIdLst),
        "out_slide_count": len(po.slides._sldIdLst),
    }


def estimate_overflow(slide, safety=1.35, default_pt=18):
    """HEURISTIC ONLY. Flags text shapes likely to overflow their frame."""
    flags = []
    for sh in slide.shapes:
        if not sh.has_text_frame or not sh.text_frame.text.strip():
            continue
        if not (sh.width and sh.height):
            continue
        size = default_pt
        for para in sh.text_frame.paragraphs:
            got = False
            for run in para.runs:
                if run.font.size:
                    size = run.font.size.pt
                    got = True
                    break
            if got:
                break
        box_w_pt = sh.width / EMU_PER_IN * 72.0
        box_h_pt = sh.height / EMU_PER_IN * 72.0
        chars = max(8, int(box_w_pt / (size * 0.55)))
        lines = 0
        for para in sh.text_frame.paragraphs:
            lines += max(1, -(-len(para.text or "") // chars))
        needed_pt = lines * size * 1.25
        if needed_pt > box_h_pt * safety:
            flags.append({
                "shape": sh.name,
                "est_needed_pt": round(needed_pt),
                "box_pt": round(box_h_pt),
                "note": "estimate only; confirm on rendered PDF/PNG",
            })
    return flags


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def _load_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def main(argv=None):
    ap = argparse.ArgumentParser(description="python-pptx deck helper")
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("inspect"); p.add_argument("pptx")
    p = sub.add_parser("theme"); p.add_argument("pptx")
    p = sub.add_parser("build")
    p.add_argument("--template", required=True)
    p.add_argument("--spec", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("diff"); p.add_argument("a"); p.add_argument("b")
    p = sub.add_parser("check-evidence"); p.add_argument("json")
    p = sub.add_parser("check-plan"); p.add_argument("json")
    p = sub.add_parser("preservation"); p.add_argument("source"); p.add_argument("out")

    args = ap.parse_args(argv)
    if args.cmd == "inspect":
        print(json.dumps(inspect(args.pptx), ensure_ascii=False, indent=2))
    elif args.cmd == "theme":
        print(json.dumps(theme_fonts(args.pptx), ensure_ascii=False, indent=2))
    elif args.cmd == "build":
        log = build(args.template, _load_json(args.spec), args.out,
                    spec_dir=os.path.dirname(os.path.abspath(args.spec)))
        print(json.dumps(log, ensure_ascii=False, indent=2))
    elif args.cmd == "diff":
        print(json.dumps(diff_decks(args.a, args.b), ensure_ascii=False, indent=2))
    elif args.cmd == "check-evidence":
        print(json.dumps(check_evidence_map(_load_json(args.json)),
                         ensure_ascii=False, indent=2))
    elif args.cmd == "check-plan":
        print(json.dumps(check_plan(_load_json(args.json)),
                         ensure_ascii=False, indent=2))
    elif args.cmd == "preservation":
        print(json.dumps(verify_preservation(args.source, args.out),
                         ensure_ascii=False, indent=2))
    else:
        ap.print_help()
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
