"""Audit pictures in a python-pptx Presentation.

``audit(prs, tolerance=0.015)`` inspects native picture shapes on every slide
(descending into groups), records geometry/crop/source facts and reports
aspect-ratio distortion, invalid crops and fully off-canvas images. Anything
that cannot be verified (vector formats, unknown group transforms, unreadable
source metadata) is reported under ``review`` instead of being guessed at.
The presentation is never modified.
"""

from __future__ import annotations

import hashlib

from pptx.oxml.ns import qn
from pptx.shapes.group import GroupShape
from pptx.shapes.picture import Picture

EMU_PER_INCH = 914400
_CROPS = ("left", "top", "right", "bottom")
_VECTOR = {"wmf", "emf", "svg"}


def _rotation(shape):
    try:
        return float(getattr(shape, "rotation", 0.0)) % 360.0
    except Exception:
        return 0.0


def _emu(shape, attr):
    try:
        value = getattr(shape, attr)
    except Exception:
        return 0
    return int(value) if value is not None else 0


def _inches(emu):
    return round(emu / EMU_PER_INCH, 4)


def _local_group_transform(group):
    """Map group child coordinates -> parent coordinates as (sx, sy, dx, dy)."""
    grp_sp_pr = group._element.find(qn("p:grpSpPr"))
    if grp_sp_pr is None:
        return None
    xfrm = grp_sp_pr.find(qn("a:xfrm"))
    if xfrm is None or any(xfrm.get(k) in ('1','true') for k in ('flipH','flipV')):
        return None
    try:
        off = xfrm.find(qn("a:off"))
        ext = xfrm.find(qn("a:ext"))
        ch_off = xfrm.find(qn("a:chOff"))
        ch_ext = xfrm.find(qn("a:chExt"))
        ox, oy = int(off.get("x")), int(off.get("y"))
        ex, ey = int(ext.get("cx")), int(ext.get("cy"))
        cox, coy = int(ch_off.get("x")), int(ch_off.get("y"))
        cex, cey = int(ch_ext.get("cx")), int(ch_ext.get("cy"))
    except (AttributeError, TypeError, ValueError):
        return None
    if cex == 0 or cey == 0:
        return None
    sx, sy = ex / cex, ey / cey
    return sx, sy, ox - cox * sx, oy - coy * sy


def _compose(parent, child):
    psx, psy, pdx, pdy = parent
    csx, csy, cdx, cdy = child
    return psx * csx, psy * csy, cdx * psx + pdx, cdy * psy + pdy


def audit(prs, tolerance=0.015):
    """Return a JSON-compatible dict describing pictures and detected issues."""
    tolerance = float(tolerance)
    result = {"pictures": [], "issues": [], "review": []}
    slide_w = getattr(prs, "slide_width", None)
    slide_h = getattr(prs, "slide_height", None)

    for page, slide in enumerate(prs.slides, start=1):
        try:
            _walk(slide.shapes, page, (), (1.0, 1.0, 0.0, 0.0), True, result,
                  (slide_w, slide_h), tolerance)
        except Exception as exc:  # keep auditing the remaining slides
            result["review"].append(
                "slide %d: unable to inspect shapes (%s: %s)"
                % (page, type(exc).__name__, exc)
            )
    return result


def _walk(shapes, page, path, xf, verified, out, slide, tol):
    for shape in shapes:
        if isinstance(shape, GroupShape):
            gid = int(shape.shape_id)
            rot = _rotation(shape)
            local = _local_group_transform(shape) if not rot else None
            if local is None:
                reason = "rotation present" if rot else "missing or zero chExt"
                out["review"].append(
                    "slide %d group shape %d: group transform could not be "
                    "verified (%s); nested pictures are recorded but their "
                    "geometry is not validated" % (page, gid, reason)
                )
                _walk(shape.shapes, page, path + (gid,), xf, False, out, slide, tol)
            else:
                _walk(shape.shapes, page, path + (gid,), _compose(xf, local),
                      verified, out, slide, tol)
        elif isinstance(shape, Picture):
            _audit_picture(shape, page, path, xf, verified, out, slide, tol)


def _audit_picture(pic, page, path, xf, verified, out, slide, tol):
    sid = int(pic.shape_id)
    where = "slide %d picture shape %d" % (page, sid)
    sx, sy, dx, dy = xf
    left, top = _emu(pic, "left"), _emu(pic, "top")
    width, height = _emu(pic, "width"), _emu(pic, "height")
    eff_l, eff_t = left * sx + dx, top * sy + dy
    eff_w, eff_h = width * sx, height * sy
    rot = _rotation(pic)
    if rot:
        out["review"].append(
            "%s: rotated %g degrees; off-canvas bounds not validated"
            % (where, rot)
        )

    crop = None
    try:
        crop = {key: float(getattr(pic, "crop_" + key)) for key in _CROPS}
    except Exception as exc:
        out["review"].append(
            "%s: crop fractions unavailable (%s: %s); crop not validated"
            % (where, type(exc).__name__, exc)
        )

    crop_problems = []
    vw = vh = None
    if crop is not None:
        if any(value < 0 for value in crop.values()):
            out["review"].append(where+": negative crop may add padding. Review framing.")
        vw = 1.0 - crop["left"] - crop["right"]
        vh = 1.0 - crop["top"] - crop["bottom"]
        if vw <= 0:
            crop_problems.append("horizontal crop removes the full width")
        if vh <= 0:
            crop_problems.append("vertical crop removes the full height")
        if crop_problems:
            out["issues"].append(
                "%s: invalid crop (left=%.4f, top=%.4f, right=%.4f, "
                "bottom=%.4f): %s"
                % (where, crop["left"], crop["top"], crop["right"],
                   crop["bottom"], "; ".join(crop_problems))
            )

    source = None
    try:
        image = pic.image
    except Exception as exc:
        image = None
        out["review"].append(
            "%s: picture source unavailable (%s: %s); source checks skipped"
            % (where, type(exc).__name__, exc)
        )
    if image is not None:
        try:
            blob = image.blob
            try:
                px_w, px_h = int(image.px_width), int(image.px_height)
            except Exception:
                px_w, px_h = int(image.size[0]), int(image.size[1])
            ext = str(image.ext).lower()
            try:
                raw_dpi = image.dpi
                dpi = [int(raw_dpi[0]), int(raw_dpi[1])] if raw_dpi else None
            except Exception:
                dpi = None
            if dpi and (dpi[0] <= 0 or dpi[1] <= 0):
                dpi = None
            source = {
                "extension": ext,
                "content_type": str(image.content_type),
                "filename": getattr(image, "filename", None),
                "pixels": [px_w, px_h],
                "dpi": dpi,
                "sha256": hashlib.sha256(blob).hexdigest(),
            }
        except Exception as exc:
            source = None
            out["review"].append(
                "%s: source metadata unreadable (%s: %s); source checks skipped"
                % (where, type(exc).__name__, exc)
            )

    vector = bool(source and source["extension"] in _VECTOR)
    if vector:
        out["review"].append(
            "%s: vector image (%s); stretch and effective PPI not validated"
            % (where, source["extension"])
        )
    elif source and source["dpi"] is None:
        out["review"].append(
            "%s: native DPI unavailable; stretch computed from pixel aspect"
            % where
        )

    vis_px_w = vis_px_h = None
    if source is not None and vw and vh:
        vis_px_w = source["pixels"][0] * vw
        vis_px_h = source["pixels"][1] * vh

    record = {
        "page": page,
        "shape_id": sid,
        "name": str(getattr(pic, "name", "")),
        "group_path": list(path),
        "verified": bool(verified),
        "crop": (
            {key: round(crop[key], 6) for key in _CROPS} if crop is not None else None
        ),
        "position": {
            "left": int(round(eff_l)) if verified else left,
            "top": int(round(eff_t)) if verified else top,
            "width": int(round(eff_w)) if verified else width,
            "height": int(round(eff_h)) if verified else height,
        },
        "size_inches": None,
        "display_aspect": None,
        "source_aspect": None,
        "stretch": None,
        "effective_ppi": None,
        "source": source,
    }
    if verified:
        record["size_inches"] = {
            "width": _inches(eff_w),
            "height": _inches(eff_h),
        }

    if verified and eff_h > 0:
        record["display_aspect"] = round(eff_w / eff_h, 4)

    if (verified and source is not None and not vector and crop_problems == []
            and vis_px_w and vis_px_h and eff_w > 0 and eff_h > 0):
        dpi = source["dpi"]
        if dpi:
            expected = (vis_px_w / dpi[0]) / (vis_px_h / dpi[1])
        else:
            expected = vis_px_w / vis_px_h
        displayed = eff_w / eff_h
        stretch = displayed / expected - 1.0
        record["source_aspect"] = round(expected, 4)
        record["stretch"] = round(stretch, 4)
        record["effective_ppi"] = [
            round(vis_px_w / (eff_w / EMU_PER_INCH), 1),
            round(vis_px_h / (eff_h / EMU_PER_INCH), 1),
        ]
        if abs(stretch) > tol:
            out["issues"].append(
                "%s: displayed aspect %.4f vs source aspect %.4f -> "
                "stretch %+.1f%% exceeds tolerance +/-%.1f%%"
                % (where, displayed, expected, stretch * 100.0, tol * 100.0)
            )

    if verified and slide and slide[0] and slide[1]:
        if eff_w <= 0 or eff_h <= 0:
            out["issues"].append(
                "%s: displayed size is not positive (width=%d EMU, "
                "height=%d EMU)" % (where, int(eff_w), int(eff_h))
            )
        elif not rot and (eff_l + eff_w <= 0 or eff_t + eff_h <= 0
                          or eff_l >= slide[0] or eff_t >= slide[1]):
            out["issues"].append(
                "%s: picture lies fully outside the slide canvas "
                "(left=%.3fin, top=%.3fin, width=%.3fin, height=%.3fin)"
                % (where, _inches(eff_l), _inches(eff_t),
                   _inches(eff_w), _inches(eff_h))
            )

    out["pictures"].append(record)


# ---------------------------------------------------------------------------
# Local self-test (generated in-memory presentation, no external files)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import json
    import struct
    import zlib
    from io import BytesIO

    from pptx import Presentation
    from pptx.util import Inches

    def make_png(width, height, rgb=(200, 30, 30)):
        raw = b"".join(b"\x00" + bytes(rgb) * width for _ in range(height))

        def chunk(tag, data):
            crc = zlib.crc32(tag + data) & 0xFFFFFFFF
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

        ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))

    def png_stream(width, height):
        return BytesIO(make_png(width, height))

    prs = Presentation()
    blank = prs.slide_layouts[6]

    # Slide 1: proportional and cropped-but-proportional -> no issues.
    s1 = prs.slides.add_slide(blank)
    s1.shapes.add_picture(png_stream(200, 100), Inches(1), Inches(1),
                          Inches(4), Inches(2))
    cropped = s1.shapes.add_picture(png_stream(200, 100), Inches(5), Inches(1),
                                    Inches(2), Inches(2))
    cropped.crop_left = 0.25
    cropped.crop_right = 0.25

    # Slide 2: stretched and fully off-canvas -> two issues.
    s2 = prs.slides.add_slide(blank)
    s2.shapes.add_picture(png_stream(200, 100), Inches(1), Inches(1),
                          Inches(3), Inches(3))
    s2.shapes.add_picture(png_stream(200, 100), Inches(12), Inches(1),
                          Inches(2), Inches(1))

    # Slide 3: picture nested in a group (transform verification varies).
    group_note = "skipped"
    try:
        s3 = prs.slides.add_slide(blank)
        group = s3.shapes.add_group_shape()
        group.shapes.add_picture(png_stream(120, 80), Inches(0), Inches(0),
                                 Inches(2), Inches(1))
        group_note = "created"
    except Exception as exc:  # pragma: no cover - depends on python-pptx version
        group_note = "skipped: %s" % exc

    buf = BytesIO()
    prs.save(buf)
    buf.seek(0)
    reopened = Presentation(buf)
    result = audit(reopened)

    json.dumps(result)  # must be JSON-compatible

    slide1_issues = [i for i in result["issues"] if i.startswith("slide 1 ")]
    slide2_issues = [i for i in result["issues"] if i.startswith("slide 2 ")]
    assert slide1_issues == [], slide1_issues
    assert len(slide2_issues) == 2, slide2_issues
    assert any("stretch" in i for i in slide2_issues), slide2_issues
    assert any("outside" in i for i in slide2_issues), slide2_issues
    assert any("-50.0%" in i for i in slide2_issues), slide2_issues

    pics = result["pictures"]
    assert len(pics) == (5 if group_note == "created" else 4), len(pics)
    cropped_rec = pics[1]
    assert cropped_rec["crop"]["left"] == 0.25, cropped_rec
    assert cropped_rec["stretch"] == 0, cropped_rec
    assert len(pics[0]["source"]["sha256"]) == 64
    assert pics[0]["source"]["pixels"] == [200, 100]
    assert pics[2]["stretch"] is not None and pics[2]["stretch"] < -0.4
    assert pics[3]["position"]["left"] == 12 * 914400

    print("group:", group_note)
    print("pictures:", len(pics), "issues:", len(result["issues"]),
          "review:", len(result["review"]))
    print("OK")
