# -*- coding: utf-8 -*-
"""Deterministic orthogonal edge routing for drawkit diagrams.

The original drawkit route is kept byte-for-byte whenever it is clear.  When a
straight orthogonal route would pass through an unrelated node, a small
deterministic A* search over a coordinate grid (node edges +/- clearance) picks
the shortest few-bend detour that does not cross any node rectangle.

Only the standard library is used.  Nodes are plain dicts carrying
``_x, _y, _w, _h`` (the same convention as drawkit's internal nodes).
"""

import heapq

BEND_COST = 1000.0
CLEARANCE = 14.0
EPS = 1e-9


def box(node):
    """Axis-aligned rectangle ``(x0, y0, x1, y1)`` for an internal node."""
    x, y = float(node["_x"]), float(node["_y"])
    return x, y, x + float(node["_w"]), y + float(node["_h"])


def anchor(rect, side):
    x0, y0, x1, y1 = rect
    if side == "left":
        return x0, (y0 + y1) / 2.0
    if side == "right":
        return x1, (y0 + y1) / 2.0
    if side == "top":
        return (x0 + x1) / 2.0, y0
    return (x0 + x1) / 2.0, y1


def _inside(point, rect):
    x, y = point
    x0, y0, x1, y1 = rect
    return x0 + EPS < x < x1 - EPS and y0 + EPS < y < y1 - EPS


def _segment_crosses(p, q, rect):
    """True when an orthogonal segment enters the rectangle's interior."""
    x0, y0, x1, y1 = rect
    ax, ay = p
    bx, by = q
    if abs(ax - bx) <= EPS:  # vertical
        if not (x0 + EPS < ax < x1 - EPS):
            return False
        lo, hi = sorted((ay, by))
        return hi > y0 + EPS and lo < y1 - EPS
    if abs(ay - by) <= EPS:  # horizontal
        if not (y0 + EPS < ay < y1 - EPS):
            return False
        lo, hi = sorted((ax, bx))
        return hi > x0 + EPS and lo < x1 - EPS
    # Non-orthogonal input: sample the segment conservatively.
    steps = max(2, int(max(abs(bx - ax), abs(by - ay)) / 4.0) + 1)
    for i in range(steps + 1):
        t = i / float(steps)
        if _inside((ax + (bx - ax) * t, ay + (by - ay) * t), rect):
            return True
    return False


def path_is_clear(points, rects):
    """Check every intermediate point and segment against every rectangle.

    Source and target rectangles are intentionally included: their boundaries
    are allowed, but no segment may run through their interior.
    """
    if not points:
        return True
    for point in points:
        for rect in rects:
            if _inside(point, rect):
                return False
    for p, q in zip(points, points[1:]):
        for rect in rects:
            if _segment_crosses(p, q, rect):
                return False
    return True


def _original_points(a_rect, b_rect):
    ax = (a_rect[0] + a_rect[2]) / 2.0
    ay = (a_rect[1] + a_rect[3]) / 2.0
    bx = (b_rect[0] + b_rect[2]) / 2.0
    by = (b_rect[1] + b_rect[3]) / 2.0
    dx, dy = bx - ax, by - ay
    if abs(dx) >= abs(dy):
        s = "right" if dx >= 0 else "left"
        t = "left" if dx >= 0 else "right"
        sx, sy = anchor(a_rect, s)
        tx, ty = anchor(b_rect, t)
        mx = (sx + tx) / 2.0
        points = [(sx, sy), (mx, sy), (mx, ty), (tx, ty)]
        label = (mx, (sy + ty) / 2.0)
    else:
        s = "bottom" if dy >= 0 else "top"
        t = "top" if dy >= 0 else "bottom"
        sx, sy = anchor(a_rect, s)
        tx, ty = anchor(b_rect, t)
        my = (sy + ty) / 2.0
        points = [(sx, sy), (sx, my), (tx, my), (tx, ty)]
        label = ((sx + tx) / 2.0, my)
    return points, label


def original_points(a_rect, b_rect):
    """Public wrapper for the legacy drawkit route geometry."""
    return _original_points(a_rect, b_rect)


def points_to_d(points):
    if not points:
        return ""
    out = ["M %.1f %.1f" % points[0]]
    for x, y in points[1:]:
        out.append("L %.1f %.1f" % (x, y))
    return " ".join(out)


def _simplify(points):
    out = []
    for point in points:
        if out and abs(point[0] - out[-1][0]) <= EPS \
                and abs(point[1] - out[-1][1]) <= EPS:
            continue
        out.append(point)
    simplified = []
    for point in out:
        if len(simplified) >= 2:
            a, b = simplified[-2], simplified[-1]
            if (abs(a[0] - b[0]) <= EPS and abs(b[0] - point[0]) <= EPS) or \
               (abs(a[1] - b[1]) <= EPS and abs(b[1] - point[1]) <= EPS):
                simplified[-1] = point
                continue
        simplified.append(point)
    return simplified


def _segment_clear(p, q, rects):
    return not any(_segment_crosses(p, q, r) for r in rects)


def _grid_path(start, end, rects, clearance=CLEARANCE):
    """Shortest few-bend orthogonal path on a deterministic coordinate grid."""
    xs, ys = {round(start[0], 3), round(end[0], 3)}, \
             {round(start[1], 3), round(end[1], 3)}
    for x0, y0, x1, y1 in rects:
        xs.update((round(x0 - clearance, 3), round(x1 + clearance, 3),
                   round((x0 + x1) / 2.0, 3)))
        ys.update((round(y0 - clearance, 3), round(y1 + clearance, 3),
                   round((y0 + y1) / 2.0, 3)))
    xs, ys = sorted(xs), sorted(ys)
    ix = dict((v, i) for i, v in enumerate(xs))
    iy = dict((v, i) for i, v in enumerate(ys))
    start_ij = (ix[round(start[0], 3)], iy[round(start[1], 3)])
    goal_ij = (ix[round(end[0], 3)], iy[round(end[1], 3)])

    start_state = (start_ij[0], start_ij[1], 2)  # 2 = no previous direction
    best = {start_state: 0.0}
    prev = {}
    counter = 0
    frontier = [(0.0, counter, start_ij[0], start_ij[1], 2)]
    goal_state = None
    while frontier:
        cost, _, i, j, direction = heapq.heappop(frontier)
        state = (i, j, direction)
        if cost > best.get(state, float("inf")) + EPS:
            continue
        if (i, j) == goal_ij:
            goal_state = state
            break
        moves = [(i + 1, j, 0), (i - 1, j, 0),
                 (i, j + 1, 1), (i, j - 1, 1)]
        for ni, nj, ndir in moves:
            if ni < 0 or ni >= len(xs) or nj < 0 or nj >= len(ys):
                continue
            p = (xs[i], ys[j])
            q = (xs[ni], ys[nj])
            if not _segment_clear(p, q, rects):
                continue
            length = abs(q[0] - p[0]) + abs(q[1] - p[1])
            turn = BEND_COST if direction != 2 and direction != ndir else 0.0
            new_cost = cost + length + turn
            nstate = (ni, nj, ndir)
            if new_cost + EPS < best.get(nstate, float("inf")):
                best[nstate] = new_cost
                prev[nstate] = state
                counter += 1
                heapq.heappush(frontier, (new_cost, counter, ni, nj, ndir))

    if goal_state is None:
        return None
    states = []
    state = goal_state
    while state is not None:
        states.append(state)
        state = prev.get(state)
    states.reverse()
    return [(xs[i], ys[j]) for i, j, _ in states]


def _label_point(points):
    best, best_len = None, -1.0
    for p, q in zip(points, points[1:]):
        length = abs(q[0] - p[0]) + abs(q[1] - p[1])
        if length > best_len:
            best_len = length
            best = ((p[0] + q[0]) / 2.0, (p[1] + q[1]) / 2.0)
    return best if best is not None else (points[0] if points else (0.0, 0.0))


def route_points(a_rect, b_rect, rects):
    """Return ``(points, label)``: legacy route if clear, else a safe detour."""
    points, label = _original_points(a_rect, b_rect)
    if path_is_clear(points, rects):
        return points, label
    # Reserve a short outward stub at each port. The arrow then hits the
    # target normally even if an obstacle is centred on the original route.
    def stub(rect,point,length):
        for side,(dx,dy) in (("left",(-1,0)),("right",(1,0)),("top",(0,-1)),("bottom",(0,1))):
            if point == anchor(rect,side):
                return (point[0]+length*dx,point[1]+length*dy)
        return point
    for gap in (CLEARANCE,6.0,2.0):
        start,end=stub(a_rect,points[0],gap),stub(b_rect,points[-1],gap)
        if any(_inside(p,r) for p in (start,end) for r in rects):
            continue
        detour = _grid_path(start, end, rects)
        if detour:
            detour = _simplify([points[0]]+detour+[points[-1]])
            if len(detour) >= 2 and path_is_clear(detour, rects):
                return detour, _label_point(detour)
    return points, label


def route_nodes(a, b, obstacles=None):
    """Drawkit-compatible route returning an SVG path string and label point."""
    rects = [box(n) for n in (obstacles if obstacles is not None else [a, b])]
    points, label = route_points(box(a), box(b), rects)
    return points_to_d(points), label
