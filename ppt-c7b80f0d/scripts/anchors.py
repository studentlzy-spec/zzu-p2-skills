"""Join actual editable slides to source references. Uses python-pptx + PyMuPDF.

audit(plan_path, pptx_path) -> {"pages": [...], "issues": [...]}
Conservative: flags items for human review, never judges or fabricates science.
"""
import json
import os
import re

import fitz
from pptx import Presentation


def _s(v):
    return v if isinstance(v, str) else ("" if v is None else str(v))


def _norm(s):
    # collapse runs of whitespace so line wraps match across PDF/slide text
    return re.sub(r"\s+", " ", _s(s)).strip()


def _tok(text, token):
    # exact token/number with unit boundaries (not part of a larger word/number)
    if not token:
        return True
    pat = r"(?<![0-9A-Za-z])(?<![0-9][.,])(?<![-−+])" + re.escape(_norm(token)) + r"(?![0-9A-Za-z]|[.,][0-9])"
    return re.search(pat, text) is not None


def _slide_texts(slide):
    title = ""
    body = []
    tph = slide.shapes.title
    for sh in slide.shapes:
        if not sh.has_text_frame:
            continue
        t = sh.text_frame.text
        if tph is not None and sh == tph:
            title = t
        elif t.strip():
            body.append(t)
    notes = ""
    if slide.has_notes_slide:
        notes = slide.notes_slide.notes_text_frame.text or ""
    return title, body, notes


def _clip_ok(clip, page):
    if not isinstance(clip, (list, tuple)) or len(clip) != 4:
        return False
    try:
        x0, y0, x1, y1 = [float(c) for c in clip]
    except (TypeError, ValueError):
        return False
    if not (x0 < x1 and y0 < y1):
        return False
    if min(x1-x0,y1-y0)<3: return False
    r = page.rect
    return 0.0 <= x0 and 0.0 <= y0 and x1 <= r.width + 1 and y1 <= r.height + 1


def audit(plan_path, pptx_path):
    base = os.path.dirname(os.path.abspath(plan_path))
    with open(plan_path, "r", encoding="utf-8") as fh:
        plan = json.load(fh)
    issues = []
    pdf = fitz.open(os.path.join(base, _s(plan.get("paper"))))
    n_pages = pdf.page_count
    prs = Presentation(pptx_path)
    slides = list(prs.slides)
    pages = []
    for i, ps in enumerate(plan.get("slides", []) or []):
        rec = {"slide": i+1, "title": _s(ps.get("title")), "anchors": []}
        if i >= len(slides):
            issues.append("slide %d: no editable slide present" % i)
            pages.append(rec)
            continue
        title, body, notes = _slide_texts(slides[i])
        slide_text = _norm(" ".join([title] + body))
        i+=1
        plan_notes = _norm(ps.get("notes"))
        if plan_notes and plan_notes not in _norm(notes):
            issues.append("slide %d: note unmatched against slide notes" % i)
        for a in ps.get("anchors", []) or []:
            ar = {"page": a.get("page"), "role": a.get("role")}
            pg = a.get("page")
            ar["page_ok"] = isinstance(pg, int) and 1 <= pg <= n_pages
            if not ar["page_ok"]:
                issues.append("slide %d: anchor page %r out of bounds (1..%d)" % (i, pg, n_pages))
            if ar["page_ok"]:
                ptxt = _norm(pdf[pg - 1].get_text("text"))
                quote = _norm(a.get("quote"))
                ar["quote_ok"] = bool(quote) and quote in ptxt
                ar["observation"] = a.get("observation")
                if not ar["quote_ok"] and not (not quote and ar["observation"] and a.get("locator")):
                    issues.append("slide %d: anchor quote not found on page %d" % (i, pg))
                ar["values"] = {}
                for v in a.get("values") or []:
                    v = _s(v)
                    ok_src = _tok(ptxt, v)
                    ok_slide = _tok(slide_text, v)
                    ar["values"][v] = {"source": ok_src, "slide": ok_slide}
                    if not ok_src:
                        issues.append("slide %d: value %r not in source page %d" % (i, v, pg))
                    if not ok_slide:
                        issues.append("slide %d: value %r not displayed on slide" % (i, v))
                fid = _s(a.get("figure_id"))
                if fid:
                    ar["figure_id"] = fid
                    if not _tok(slide_text, fid) or (not _tok(ptxt, fid) and not (ar["observation"] and a.get("locator"))):
                        issues.append("slide %d: figure %r claim ungrounded" % (i, fid))
                if "clip" in a:
                    ar["clip_ok"] = _clip_ok(a.get("clip"), pdf[pg - 1])
                    if not ar["clip_ok"]:
                        issues.append("slide %d: invalid clip region %r" % (i, a.get("clip")))
            rec["anchors"].append(ar)
        pages.append(rec)
    pdf.close()
    return {"pages": pages, "issues": issues}
