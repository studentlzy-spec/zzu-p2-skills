# -*- coding: utf-8 -*-
"""Synthetic checks for deterministic orthogonal edge routing.

Run with:  python examples/test_routes.py
Uses only plain synthetic node dicts and the standard library.
"""

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_HERE, "..", "scripts"))

import orthogonal  # noqa: E402


def node(x, y, w, h):
    return {"_x": float(x), "_y": float(y), "_w": float(w), "_h": float(h)}


def _on_boundary(point, rect):
    x, y = point
    x0, y0, x1, y1 = rect
    on_vertical = (abs(x - x0) < 1e-6 or abs(x - x1) < 1e-6) and \
        (y0 - 1e-6 <= y <= y1 + 1e-6)
    on_horizontal = (abs(y - y0) < 1e-6 or abs(y - y1) < 1e-6) and \
        (x0 - 1e-6 <= x <= x1 + 1e-6)
    return on_vertical or on_horizontal


def test_clear_route_unchanged():
    a, c = node(0, 100, 80, 40), node(300, 100, 80, 40)
    d, _ = orthogonal.route_nodes(a, c, [a, c])
    expected = orthogonal.points_to_d(
        orthogonal.original_points(orthogonal.box(a), orthogonal.box(c))[0])
    assert d == expected, "clear route must stay byte-identical: %r != %r" % (d, expected)


def test_unrelated_node_does_not_force_change():
    a, b, c = node(0, 100, 80, 40), node(180, 100, 80, 40), node(360, 100, 80, 40)
    d, _ = orthogonal.route_nodes(a, b, [a, b, c])
    expected = orthogonal.points_to_d(
        orthogonal.original_points(orthogonal.box(a), orthogonal.box(b))[0])
    assert d == expected, "A->B is clear; C must not alter it"


def test_aligned_a_b_c_detours():
    a, b, c = node(0, 100, 80, 40), node(180, 100, 80, 40), node(360, 100, 80, 40)
    nodes = [a, b, c]
    rects = [orthogonal.box(n) for n in nodes]
    points, _ = orthogonal.route_points(orthogonal.box(a), orthogonal.box(c), rects)
    assert len(points) > 2, "blocked route must bend around B: %r" % (points,)
    assert orthogonal.path_is_clear(points, rects), "route must not cross B (or A/C)"
    assert _on_boundary(points[0], rects[0]), "start must sit on A"
    assert _on_boundary(points[-1], rects[2]), "end must sit on C"


def test_reverse_direction_detours():
    a, b, c = node(0, 100, 80, 40), node(180, 100, 80, 40), node(360, 100, 80, 40)
    nodes = [a, b, c]
    rects = [orthogonal.box(n) for n in nodes]
    points, _ = orthogonal.route_points(orthogonal.box(c), orthogonal.box(a), rects)
    assert len(points) > 2, "reverse blocked route must bend: %r" % (points,)
    assert orthogonal.path_is_clear(points, rects), "reverse route must not cross B"
    assert _on_boundary(points[0], rects[2]), "reverse start on C"
    assert _on_boundary(points[-1], rects[0]), "reverse end on A"


def main():
    tests = [test_clear_route_unchanged,
             test_unrelated_node_does_not_force_change,
             test_aligned_a_b_c_detours,
             test_reverse_direction_detours]
    failures = []
    for test in tests:
        try:
            test()
            print("ok   %s" % test.__name__)
        except AssertionError as exc:
            failures.append((test.__name__, str(exc)))
            print("FAIL %s: %s" % (test.__name__, exc))
    if failures:
        print("\n%d/%d failed" % (len(failures), len(tests)))
        return 1
    print("\nall %d route tests passed" % len(tests))
    return 0


if __name__ == "__main__":
    sys.exit(main())
