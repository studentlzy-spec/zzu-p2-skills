"""Read back real SVG bar rectangles and check them against plotted data.

Matplotlib draws a bar as a Rectangle patch. The SVG backend emits it as a
``<path>`` whose coordinates are page user units (points for Matplotlib), with
the origin at the top-left. This module parses the actual path coordinates --
not just the ``id`` or other path metadata -- and compares each visible bar's
left/right/top/bottom edges with the same data rectangle mapped through the
axes data transform, the true figure pixel size, the real SVG page size and a
top-left (inverted Y) page origin.

All helpers are standard-library only. The renderer passes a live Matplotlib
transform object; tests may pass a plain affine matrix instead.
"""

import math
import os
import re
import xml.etree.ElementTree as ET

DEFAULT_TOLERANCE = 0.5  # SVG user units (points), comfortably above rounding

_NUMBER_RE = re.compile(r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?")
_COMMAND_RE = re.compile(r"[MmZzLlHhVvCcSsQqTtAa]")
_TOKEN_RE = re.compile(
    r"[MmZzLlHhVvCcSsQqTtAa]|[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?"
)
_TRANSFORM_RE = re.compile(r"(matrix|translate|scale|rotate)\s*\(([^)]*)\)")

_IDENTITY = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


# ---------------------------------------------------------------------------
# Small affine helpers (SVG and display coordinate transforms)
# ---------------------------------------------------------------------------

def _compose(first, second):
    """Return the matrix that applies ``second`` then ``first``."""
    a1, b1, c1, d1, e1, f1 = first
    a2, b2, c2, d2, e2, f2 = second
    return (
        a1 * a2 + c1 * b2,
        b1 * a2 + d1 * b2,
        a1 * c2 + c1 * d2,
        b1 * c2 + d1 * d2,
        a1 * e2 + c1 * f2 + e1,
        b1 * e2 + d1 * f2 + f1,
    )


def _apply(matrix, x, y):
    a, b, c, d, e, f = matrix
    return (a * x + c * y + e, b * x + d * y + f)


def _parse_transform(text):
    """Parse the SVG transform subset Matplotlib and simple editors emit."""
    matrix = _IDENTITY
    if not text:
        return matrix
    for name, args in _TRANSFORM_RE.findall(text):
        values = [float(value) for value in _NUMBER_RE.findall(args)]
        if name == "matrix" and len(values) >= 6:
            local = tuple(values[:6])
        elif name == "translate" and values:
            local = (1.0, 0.0, 0.0, 1.0, values[0],
                     values[1] if len(values) > 1 else 0.0)
        elif name == "scale" and values:
            local = (values[0], 0.0, 0.0,
                     values[1] if len(values) > 1 else values[0], 0.0, 0.0)
        elif name == "rotate" and values:
            angle = math.radians(values[0])
            cos, sin = math.cos(angle), math.sin(angle)
            local = (cos, sin, -sin, cos, 0.0, 0.0)
            if len(values) >= 3:
                cx, cy = values[1], values[2]
                local = _compose(
                    (1.0, 0.0, 0.0, 1.0, cx, cy),
                    _compose(local, (1.0, 0.0, 0.0, 1.0, -cx, -cy)),
                )
        else:
            continue
        matrix = _compose(matrix, local)
    return matrix


def _transform_points(transform, points):
    """Map data points to display pixels via a transform object or matrix."""
    if transform is None:
        raise ValueError("a data transform is required")
    if hasattr(transform, "transform"):
        mapped = transform.transform(points)
        return [(float(point[0]), float(point[1])) for point in mapped]
    values = list(transform)
    if len(values) == 6:
        matrix = tuple(float(value) for value in values)
    elif len(values) == 3 and all(hasattr(row, "__len__") for row in values):
        (a, c, e), (b, d, f), _ = [list(row) + [0.0] * (3 - len(row))
                                   for row in values]
        matrix = (float(a), float(b), float(c), float(d), float(e), float(f))
    else:
        raise ValueError("unsupported data transform")
    return [_apply(matrix, float(x), float(y)) for x, y in points]


# ---------------------------------------------------------------------------
# SVG parsing
# ---------------------------------------------------------------------------

def _local_name(tag):
    return tag.rsplit("}", 1)[-1]


def _parse_page_size(root):
    """Return the SVG page extent in user units (viewBox wins)."""
    view_box = root.get("viewBox")
    if view_box:
        numbers = [float(value) for value in _NUMBER_RE.findall(view_box)]
        if len(numbers) >= 4 and numbers[2] > 0 and numbers[3] > 0:
            return (numbers[2], numbers[3])

    def length(value):
        if not value:
            return None
        match = _NUMBER_RE.search(value)
        if not match:
            return None
        number = float(match.group(0))
        unit = value[match.end():].strip().lower()
        if unit == "in":
            number *= 96.0
        elif unit == "pt":
            number *= 96.0 / 72.0
        elif unit == "mm":
            number *= 96.0 / 25.4
        elif unit == "cm":
            number *= 96.0 / 2.54
        return number if number > 0 else None

    width = length(root.get("width"))
    height = length(root.get("height"))
    if width and height:
        return (width, height)
    return None


def _path_points(data):
    """Parse an SVG path's coordinate points (control points included)."""
    tokens = _TOKEN_RE.findall(data or "")
    points = []
    current = (0.0, 0.0)
    start = (0.0, 0.0)
    command = None
    index = 0

    def take():
        nonlocal index
        value = float(tokens[index])
        index += 1
        return value

    while index < len(tokens):
        token = tokens[index]
        if _COMMAND_RE.match(token):
            command = token
            index += 1
            if command in "Zz":
                current = start
                points.append(current)
                continue
        if command is None:
            break
        upper = command.upper()
        relative = command.islower()
        before = index
        try:
            if upper == "M":
                x, y = take(), take()
                if relative:
                    x += current[0]
                    y += current[1]
                current = (x, y)
                start = current
                points.append(current)
                command = "l" if relative else "L"
            elif upper == "L":
                x, y = take(), take()
                if relative:
                    x += current[0]
                    y += current[1]
                current = (x, y)
                points.append(current)
            elif upper == "H":
                x = take()
                if relative:
                    x += current[0]
                current = (x, current[1])
                points.append(current)
            elif upper == "V":
                y = take()
                if relative:
                    y += current[1]
                current = (current[0], y)
                points.append(current)
            elif upper == "C":
                values = [take() for _ in range(6)]
                offsets = [current, current, current] if relative else None
                if relative:
                    values = [values[i] + offsets[i // 2][i % 2]
                              for i in range(6)]
                points.extend([(values[0], values[1]), (values[2], values[3])])
                current = (values[4], values[5])
                points.append(current)
            elif upper == "S":
                values = [take() for _ in range(4)]
                if relative:
                    values = [values[0] + current[0], values[1] + current[1],
                              values[2] + current[0], values[3] + current[1]]
                points.extend([(values[0], values[1]), (values[2], values[3])])
                current = (values[2], values[3])
            elif upper == "Q":
                values = [take() for _ in range(4)]
                if relative:
                    values = [values[0] + current[0], values[1] + current[1],
                              values[2] + current[0], values[3] + current[1]]
                points.extend([(values[0], values[1]), (values[2], values[3])])
                current = (values[2], values[3])
            elif upper == "T":
                x, y = take(), take()
                if relative:
                    x += current[0]
                    y += current[1]
                current = (x, y)
                points.append(current)
            elif upper == "A":
                values = [take() for _ in range(7)]
                x, y = values[5], values[6]
                if relative:
                    x += current[0]
                    y += current[1]
                current = (x, y)
                points.append(current)
            else:
                break
        except IndexError:
            break
        if index == before:  # defensive: no progress
            break
    return points


def _collect_own_geometry(element, matrix, points):
    tag = _local_name(element.tag)
    mapped = []
    if tag == "path":
        mapped = _path_points(element.get("d"))
    elif tag == "rect":
        x = float(element.get("x", 0.0))
        y = float(element.get("y", 0.0))
        width = float(element.get("width", 0.0))
        height = float(element.get("height", 0.0))
        mapped = [(x, y), (x + width, y), (x, y + height),
                  (x + width, y + height)]
    elif tag in {"polygon", "polyline"}:
        numbers = [float(value) for value in
                   _NUMBER_RE.findall(element.get("points", ""))]
        mapped = list(zip(numbers[0::2], numbers[1::2]))
    elif tag == "line":
        mapped = [(float(element.get("x1", 0.0)),
                   float(element.get("y1", 0.0))),
                  (float(element.get("x2", 0.0)),
                   float(element.get("y2", 0.0)))]
    elif tag == "circle":
        cx = float(element.get("cx", 0.0))
        cy = float(element.get("cy", 0.0))
        radius = float(element.get("r", 0.0))
        mapped = [(cx - radius, cy - radius), (cx + radius, cy - radius),
                  (cx - radius, cy + radius), (cx + radius, cy + radius)]
    elif tag == "ellipse":
        cx = float(element.get("cx", 0.0))
        cy = float(element.get("cy", 0.0))
        rx = float(element.get("rx", 0.0))
        ry = float(element.get("ry", 0.0))
        mapped = [(cx - rx, cy - ry), (cx + rx, cy - ry),
                  (cx - rx, cy + ry), (cx + rx, cy + ry)]
    points.extend(_apply(matrix, x, y) for x, y in mapped)


def _collect_subtree(element, parent_matrix, points):
    matrix = _compose(parent_matrix, _parse_transform(element.get("transform")))
    _collect_own_geometry(element, matrix, points)
    for child in list(element):
        _collect_subtree(child, matrix, points)


def _bbox(points):
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    x0, x1 = min(xs), max(xs)
    top, bottom = min(ys), max(ys)
    return {"x0": x0, "x1": x1, "top": top, "bottom": bottom,
            "width": x1 - x0, "height": bottom - top}


def read_svg_bar_geometry(svg_path, ids):
    """Return page size and the painted bounding box of each requested id."""
    tree = ET.parse(svg_path)
    root = tree.getroot()
    if _local_name(root.tag) != "svg":
        raise ValueError("root element is not <svg>")
    page = _parse_page_size(root)
    targets = set(ids)
    elements = {}

    def visit(element, parent_matrix):
        matrix = _compose(parent_matrix,
                          _parse_transform(element.get("transform")))
        element_id = element.get("id")
        if element_id in targets:
            if element_id in elements:
                raise ValueError("duplicate bar id: " + element_id)
            points = []
            _collect_own_geometry(element, matrix, points)
            for child in list(element):
                _collect_subtree(child, matrix, points)
            elements[element_id] = _bbox(points) if points else None
            return
        for child in list(element):
            visit(child, matrix)

    visit(root, _IDENTITY)
    return {"page": page, "elements": elements}


# ---------------------------------------------------------------------------
# Expected geometry
# ---------------------------------------------------------------------------

def compute_expected_svg_bars(bars, transform, pixel_size, page_size):
    """Map data bar rectangles to expected SVG page endpoints.

    ``bars`` items carry ``id``, data ``x`` centre, ``width`` (data units),
    ``y`` value and ``baseline``. ``pixel_size`` is the Matplotlib figure
    canvas size in display pixels (inches * dpi) and ``page_size`` is the real
    SVG page extent in user units. Display Y points up; SVG Y points down.
    """
    pixel_width, pixel_height = [float(value) for value in pixel_size]
    page_width, page_height = [float(value) for value in page_size]
    if pixel_width <= 0 or pixel_height <= 0:
        raise ValueError("pixel_size must be positive")
    if page_width <= 0 or page_height <= 0:
        raise ValueError("page_size must be positive")
    scale_x = page_width / pixel_width
    scale_y = page_height / pixel_height

    expected = []
    for bar in bars:
        centre = float(bar["x"])
        width = float(bar["width"])
        value = float(bar["y"])
        baseline = float(bar.get("baseline", 0.0))
        corners = [
            (centre - width / 2.0, baseline),
            (centre + width / 2.0, baseline),
            (centre - width / 2.0, value),
            (centre + width / 2.0, value),
        ]
        display = _transform_points(transform, corners)
        page_points = [
            (display_x * scale_x, (pixel_height - display_y) * scale_y)
            for display_x, display_y in display
        ]
        xs = [point[0] for point in page_points]
        ys = [point[1] for point in page_points]
        expected.append({
            "id": bar["id"],
            "x0": min(xs),
            "x1": max(xs),
            "top": min(ys),
            "bottom": max(ys),
            "width": max(xs) - min(xs),
        })
    return expected


# ---------------------------------------------------------------------------
# Comparison and public checks
# ---------------------------------------------------------------------------

def _public(box):
    return {key: round(float(box[key]), 6)
            for key in ("x0", "x1", "top", "bottom", "width") if key in box}


def _skip(reason, chart_type, tolerance):
    return {
        "check": "svg_bar_geometry",
        "status": "skipped",
        "complete": False,
        "reason": reason,
        "chart_type": chart_type,
        "tolerance": tolerance,
        "n_expected": 0,
        "n_checked": 0,
        "n_mismatched": 0,
        "bars": [],
    }


def _compare(expected, actual_by_id, page, tolerance):
    findings = []
    mismatched = 0
    unverified = 0
    for item in expected:
        bar_id = item["id"]
        actual = actual_by_id.get(bar_id)
        expected_public = _public(item)
        if actual is None:
            findings.append({
                "id": bar_id, "status": "missing",
                "expected": expected_public, "actual": None, "deltas": None,
            })
            mismatched += 1
            continue
        actual_public = _public(actual)
        if not all(math.isfinite(float(value))
                   for value in (item["x0"], item["x1"],
                                 item["top"], item["bottom"])):
            findings.append({
                "id": bar_id, "status": "unverified",
                "reason": "non-finite expected geometry",
                "expected": expected_public, "actual": actual_public,
                "deltas": None,
            })
            unverified += 1
            continue
        deltas = {
            "x0": actual["x0"] - item["x0"],
            "x1": actual["x1"] - item["x1"],
            "top": actual["top"] - item["top"],
            "bottom": actual["bottom"] - item["bottom"],
            "width": actual["width"] - item["width"],
        }
        ok = all(abs(deltas[key]) <= tolerance
                 for key in ("x0", "x1", "top", "bottom"))
        findings.append({
            "id": bar_id,
            "status": "pass" if ok else "fail",
            "expected": expected_public,
            "actual": actual_public,
            "deltas": {key: round(value, 6) for key, value in deltas.items()},
        })
        if not ok:
            mismatched += 1

    status = "fail" if mismatched or unverified else "pass"
    return {
        "check": "svg_bar_geometry",
        "status": status,
        "complete": status == "pass" and unverified == 0,
        "tolerance": tolerance,
        "page": ({"width": round(page[0], 6), "height": round(page[1], 6)}
                 if page else None),
        "n_expected": len(expected),
        "n_checked": len(expected) - mismatched - unverified,
        "n_mismatched": mismatched,
        "n_unverified": unverified,
        "bars": findings,
    }


def check_expected_svg(svg_path, expected_bars, tolerance=DEFAULT_TOLERANCE):
    """Compare already-computed expected SVG endpoints with a real SVG."""
    if not svg_path or not os.path.isfile(svg_path):
        return _skip("no_svg", "bar", tolerance)
    if not expected_bars:
        return _skip("no_bars", "bar", tolerance)
    try:
        geometry = read_svg_bar_geometry(
            svg_path, [item["id"] for item in expected_bars])
    except Exception as exc:  # malformed/unreadable export must not pass
        return {
            "check": "svg_bar_geometry",
            "status": "fail",
            "complete": False,
            "reason": f"svg_parse_error: {type(exc).__name__}: {exc}",
            "tolerance": tolerance,
            "n_expected": len(expected_bars),
            "n_checked": 0,
            "n_mismatched": len(expected_bars),
            "bars": [],
        }
    return _compare(expected_bars, geometry["elements"], geometry["page"],
                    tolerance)


def check_bar_geometry(svg_path, bars, transform=None, pixel_size=None,
                       chart_type="bar", tolerance=DEFAULT_TOLERANCE):
    """Verify every expected bar rectangle against the exported SVG.

    Returns a structured report. A mismatch yields ``status: "fail"`` (the
    caller fails the export closed); non-bar charts, a missing SVG or an empty
    bar set return ``status: "skipped"`` without touching any file.
    """
    if chart_type != "bar":
        return _skip("nonbar", chart_type, tolerance)
    if not svg_path or not os.path.isfile(svg_path):
        return _skip("no_svg", chart_type, tolerance)
    if not bars:
        return _skip("no_bars", chart_type, tolerance)
    if transform is None or not pixel_size:
        return {
            "check": "svg_bar_geometry",
            "status": "fail",
            "complete": False,
            "reason": "missing_transform",
            "chart_type": chart_type,
            "tolerance": tolerance,
            "n_expected": len(bars),
            "n_checked": 0,
            "n_mismatched": len(bars),
            "bars": [],
        }
    try:
        geometry = read_svg_bar_geometry(svg_path, [bar["id"] for bar in bars])
    except Exception as exc:
        return {
            "check": "svg_bar_geometry",
            "status": "fail",
            "complete": False,
            "reason": f"svg_parse_error: {type(exc).__name__}: {exc}",
            "chart_type": chart_type,
            "tolerance": tolerance,
            "n_expected": len(bars),
            "n_checked": 0,
            "n_mismatched": len(bars),
            "bars": [],
        }
    if not geometry["page"]:
        return {
            "check": "svg_bar_geometry",
            "status": "fail",
            "complete": False,
            "reason": "missing_page_size",
            "chart_type": chart_type,
            "tolerance": tolerance,
            "n_expected": len(bars),
            "n_checked": 0,
            "n_mismatched": len(bars),
            "bars": [],
        }
    expected = None
    try:
        expected = compute_expected_svg_bars(
            bars, transform, pixel_size, geometry["page"])
    except Exception as exc:
        return {
            "check": "svg_bar_geometry",
            "status": "fail",
            "complete": False,
            "reason": f"transform_error: {type(exc).__name__}: {exc}",
            "chart_type": chart_type,
            "tolerance": tolerance,
            "n_expected": len(bars),
            "n_checked": 0,
            "n_mismatched": len(bars),
            "bars": [],
        }
    report = _compare(expected, geometry["elements"], geometry["page"],
                      tolerance)
    report["chart_type"] = chart_type
    report["pixel_size"] = [round(float(value), 6) for value in pixel_size]
    return report
