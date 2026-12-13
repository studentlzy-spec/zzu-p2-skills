"""Orthogonal wire-integrity audit for scientific illustrations.

Public API
----------
audit(boxes, edges, routes) -> list[str]

boxes  : {node_id: [x, y, w, h]}
edges  : [{"id": str, "src": node_id, "dst": node_id,
           "src_side": "left"/"right"/"top"/"bottom",   # optional
           "dst_side": ...}]                            # optional
routes : {edge_id: [[x, y], ...]}   # polyline read from the rendered SVG

Returns a deterministic list of human-readable diagnostic strings.  Every
string names the offending edge id(s) and a bracketed issue category.

Coordinates follow SVG convention: y grows downward, so "top" is the smaller
y edge and "bottom" the larger one.
"""

EPS = 1e-6

_OUT = {"left": (-1.0, 0.0), "right": (1.0, 0.0),
        "top": (0.0, -1.0), "bottom": (0.0, 1.0)}


# --------------------------------------------------------------------------- #
# small numeric helpers
# --------------------------------------------------------------------------- #
def _close(a, b):
    return abs(a - b) <= EPS


def _fmt(pt):
    return "(%.6g, %.6g)" % (pt[0], pt[1])


def _bounds(box):
    x, y, w, h = box
    return (min(x, x + w), min(y, y + h), max(x, x + w), max(y, y + h))


def _sides(px, py, bounds):
    x0, y0, x1, y1 = bounds
    if not (x0-EPS <= px <= x1+EPS and y0-EPS <= py <= y1+EPS):return []
    found = []
    if _close(px, x0):
        found.append("left")
    if _close(px, x1):
        found.append("right")
    if _close(py, y0):
        found.append("top")
    if _close(py, y1):
        found.append("bottom")
    return found


def _on_perimeter(px, py, bounds):
    return bool(_sides(px, py, bounds))


def _on_side(px, py, side, bounds):
    x0, y0, x1, y1 = bounds
    if side == "left":
        return _close(px, x0) and y0 - EPS <= py <= y1 + EPS
    if side == "right":
        return _close(px, x1) and y0 - EPS <= py <= y1 + EPS
    if side == "top":
        return _close(py, y0) and x0 - EPS <= px <= x1 + EPS
    if side == "bottom":
        return _close(py, y1) and x0 - EPS <= px <= x1 + EPS
    return False


def _inside(px, py, bounds):
    x0, y0, x1, y1 = bounds
    return x0 + EPS < px < x1 - EPS and y0 + EPS < py < y1 - EPS


def _hits_interior(p, q, bounds):
    """True if the axis-aligned segment p-q overlaps a box interior."""
    (px, py), (qx, qy) = p, q
    x0, y0, x1, y1 = bounds
    if _close(py, qy):                                   # horizontal
        cy = py
        if not (y0 + EPS < cy < y1 - EPS):
            return False
        lo = max(min(px, qx), x0)
        hi = min(max(px, qx), x1)
        return hi - lo > EPS
    if _close(px, qx):                                   # vertical
        cx = px
        if not (x0 + EPS < cx < x1 - EPS):
            return False
        lo = max(min(py, qy), y0)
        hi = min(max(py, qy), y1)
        return hi - lo > EPS
    return False


def _outward(p0, p1, bounds, side):
    sides = [side] if side else _sides(p0[0], p0[1], bounds)
    if not sides:
        return False
    vx, vy = p1[0] - p0[0], p1[1] - p0[1]
    if _close(vx, 0) and _close(vy, 0):
        return False
    for s in sides:
        ox, oy = _OUT[s]
        if _close(vx * oy - vy * ox, 0) and vx * ox + vy * oy > EPS:
            return True
    return False


def _inward(prev, end, bounds, side):
    sides = [side] if side else _sides(end[0], end[1], bounds)
    if not sides:
        return False
    vx, vy = end[0] - prev[0], end[1] - prev[1]
    if _close(vx, 0) and _close(vy, 0):
        return False
    for s in sides:
        ix, iy = -_OUT[s][0], -_OUT[s][1]
        if _close(vx * iy - vy * ix, 0) and vx * ix + vy * iy > EPS:
            return True
    return False


# --------------------------------------------------------------------------- #
# per-edge checks
# --------------------------------------------------------------------------- #
def _check_port(issues, eid, node, side, pt, next_pt, bounds_map, is_src):
    tag = "source" if is_src else "target"
    if node not in bounds_map:
        issues.append("edge %s [%s-node]: node %s has no box"
                      % (eid, tag, node))
        return
    b = bounds_map[node]
    if not _on_perimeter(pt[0], pt[1], b):
        issues.append("edge %s [%s-perimeter]: point %s not on box %s perimeter"
                      % (eid, tag, _fmt(pt), node))
        return
    if side is not None and not _on_side(pt[0], pt[1], side, b):
        issues.append("edge %s [%s-side]: point %s not on requested side '%s' "
                      "of box %s" % (eid, tag, _fmt(pt), side, node))
        return
    if is_src:
        if not _outward(pt, next_pt, b, side):
            issues.append("edge %s [depart-outward]: does not leave box %s "
                          "outward from %s" % (eid, node, _fmt(pt)))
    else:
        if not _inward(next_pt, pt, b, side):
            issues.append("edge %s [arrive-inward]: does not enter box %s "
                          "inward at %s" % (eid, node, _fmt(pt)))


def _check_edge(issues, edge, pts, bounds_map):
    eid = edge["id"]
    p0, p1 = pts[0], pts[-1]

    _check_port(issues, eid, edge.get("src"), edge.get("src_side"),
                p0, pts[1], bounds_map, True)
    _check_port(issues, eid, edge.get("dst"), edge.get("dst_side"),
                p1, pts[-2], bounds_map, False)

    # segments: zero length, diagonal, box interiors
    for i in range(len(pts) - 1):
        p, q = pts[i], pts[i + 1]
        if _close(p[0], q[0]) and _close(p[1], q[1]):
            issues.append("edge %s [zero-length]: segment at %s"
                          % (eid, _fmt(p)))
            continue
        if not _close(p[0], q[0]) and not _close(p[1], q[1]):
            issues.append("edge %s [diagonal]: segment %s -> %s"
                          % (eid, _fmt(p), _fmt(q)))
            continue
        for node, b in bounds_map.items():
            if _hits_interior(p, q, b):
                issues.append("edge %s [box-interior]: segment %s -> %s "
                              "enters interior of box %s"
                              % (eid, _fmt(p), _fmt(q), node))

    # interior bends
    for i in range(1, len(pts) - 1):
        pt = pts[i]
        for node, b in bounds_map.items():
            if _inside(pt[0], pt[1], b):
                issues.append("edge %s [bend-interior]: bend at %s inside "
                              "box %s" % (eid, _fmt(pt), node))


# --------------------------------------------------------------------------- #
# pairwise checks between different paths
# --------------------------------------------------------------------------- #
def _segments(pts):
    return [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]


def _crossing(horiz, vert):
    (hx0, hy), (hx1, _) = horiz
    (vx, vy0), (_, vy1) = vert
    x, y = vx, hy
    if (min(hx0, hx1) + EPS < x < max(hx0, hx1) - EPS and
            min(vy0, vy1) + EPS < y < max(vy0, vy1) - EPS):
        return "perpendicular crossing at %s" % _fmt((x, y))
    return None


def _pair_issue(a, b, c, d):
    """a-b and c-d are segments of two different paths."""
    ab_h = _close(a[1], b[1])
    ab_v = _close(a[0], b[0])
    cd_h = _close(c[1], d[1])
    cd_v = _close(c[0], d[0])

    if ab_h and cd_h and _close(a[1], c[1]):            # collinear horizontal
        lo = max(min(a[0], b[0]), min(c[0], d[0]))
        hi = min(max(a[0], b[0]), max(c[0], d[0]))
        if hi - lo > EPS:
            return ("shared collinear segment %s -> %s"
                    % (_fmt((lo, a[1])), _fmt((hi, a[1]))))
    elif ab_v and cd_v and _close(a[0], c[0]):          # collinear vertical
        lo = max(min(a[1], b[1]), min(c[1], d[1]))
        hi = min(max(a[1], b[1]), max(c[1], d[1]))
        if hi - lo > EPS:
            return ("shared collinear segment %s -> %s"
                    % (_fmt((a[0], lo)), _fmt((a[0], hi))))
    elif ab_h and cd_v:
        return _crossing((a, b), (c, d))
    elif ab_v and cd_h:
        return _crossing((c, d), (a, b))
    return None


def _check_pairs(issues, order, paths):
    for i in range(len(order)):
        for j in range(i + 1, len(order)):
            ida, idb = order[i], order[j]
            for a, b in _segments(paths[ida]):
                for c, d in _segments(paths[idb]):
                    msg = _pair_issue(a, b, c, d)
                    if msg:
                        issues.append("edges %s,%s [%s]: %s"
                                      % (ida, idb,
                                         "shared-collinear"
                                         if msg.startswith("shared") else "crossing",
                                         msg))


# --------------------------------------------------------------------------- #
# entry point
# --------------------------------------------------------------------------- #
def audit(boxes, edges, routes):
    issues = []
    bounds_map = {n: _bounds(b) for n, b in boxes.items()}

    known = {e["id"] for e in edges}
    for eid in routes:
        if eid not in known:
            issues.append("edge %s [extra-route]: route present but edge "
                          "undefined" % eid)

    paths = {}
    for e in edges:
        eid = e["id"]
        raw = routes.get(eid)
        if raw is None:
            issues.append("edge %s [missing-route]: no route (%s -> %s)"
                          % (eid, e.get("src"), e.get("dst")))
            continue
        pts = [(float(p[0]), float(p[1])) for p in raw]
        if len(pts) < 2:
            issues.append("edge %s [route-shape]: route has fewer than 2 points"
                          % eid)
            continue
        paths[eid] = pts
        _check_edge(issues, e, pts, bounds_map)

    order = [e["id"] for e in edges if e["id"] in paths]
    _check_pairs(issues, order, paths)
    return issues
