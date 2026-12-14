"""Regression tests for SVG bar-geometry verification (synthetic inputs only).

Run from the independent workspace root:

    py -3 -B examples/test_bar_geometry.py

The tests render the shipped synthetic bar specs, read the actual SVG bar
rectangles back, confirm grouped/negative geometry, and mutate exactly one
bar while retaining its ``id`` to prove that a moved mark is detected.
"""

import importlib.util
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPTS = os.path.join(ROOT, "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from chartlib.barcheck import (  # noqa: E402
    check_bar_geometry,
    check_expected_svg,
)
from chartlib.render import render_chart  # noqa: E402
from chartlib.spec import load_json  # noqa: E402


def _bar_report(manifest):
    for record in manifest.get("export_checks", []):
        if record.get("format") == "svg" and "bar_geometry" in record:
            return record["bar_geometry"]
    raise AssertionError("svg export check is missing bar_geometry findings")


def _actual_box(report, bar_id):
    for bar in report["bars"]:
        if bar["id"] == bar_id and bar["actual"]:
            return bar["actual"]
    raise AssertionError(f"no actual geometry for {bar_id!r}")


def _replace_bar_path_d(text, bar_id, new_d):
    """Replace the first painted <path d> belonging to ``bar_id``."""
    anchor = text.index(f'id="{bar_id}"')
    tag_start = text.rfind("<", 0, anchor)
    tag_end = text.index(">", anchor) + 1
    tag = text[tag_start:tag_end]
    if tag.lstrip().lower().startswith("<path"):
        start, end = tag_start, tag_end
    else:
        start = text.index("<path", tag_end)
        end = text.index(">", start) + 1
    element = text[start:end]
    replaced, count = re.subn(r'd="[^"]*"', f'd="{new_d}"', element, count=1)
    if count != 1:
        raise AssertionError(f"no path d attribute found for {bar_id!r}")
    return text[:start] + replaced + text[end:]


def _rect_d(box, dx):
    x0 = box["x0"] + dx
    x1 = box["x1"] + dx
    return (
        f"M {x0:.6f} {box['top']:.6f} "
        f"L {x0:.6f} {box['bottom']:.6f} "
        f"L {x1:.6f} {box['bottom']:.6f} "
        f"L {x1:.6f} {box['top']:.6f} Z"
    )


def _negative_grouped_spec():
    return {
        "schema_version": "1.0",
        "case_id": "negative-grouped-bars",
        "chart": {
            "type": "bar",
            "title": "Synthetic grouped negative bars (illustrative)",
        },
        "source": {
            "kind": "inline",
            "origin": "Synthetic inline data for tests; not a measurement.",
            "columns": ["phase", "a", "b"],
            "rows": [["alpha", -1.5, 0.8], ["beta", -0.6, -1.2]],
        },
        "series": [
            {
                "id": "neg_a",
                "name": "Synthetic negative A",
                "symbol": "circle",
                "x": {"field": "phase", "rows": [1, 2], "type": "category"},
                "y": {"field": "a", "rows": [1, 2], "type": "number",
                      "unit": "a.u."},
            },
            {
                "id": "neg_b",
                "name": "Synthetic negative B",
                "symbol": "square",
                "x": {"field": "phase", "rows": [1, 2], "type": "category"},
                "y": {"field": "b", "rows": [1, 2], "type": "number",
                      "unit": "a.u."},
            },
        ],
        "axes": {
            "x": {"scale": "linear", "label": {"text": "Synthetic phase"}},
            "y": {"scale": "linear",
                  "label": {"text": "Response", "unit": "a.u."}},
        },
        "legend": {"show": False},
    }


@unittest.skipUnless(importlib.util.find_spec("matplotlib") is not None,
                     "matplotlib is required to render SVG test fixtures")
class BarGeometryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory(prefix="barcheck-")
        cls.tmp = cls._tmp.name

        materials_spec = load_json(
            os.path.join(HERE, "synthetic_materials.bar.spec.json"))
        cls.materials = render_chart(
            materials_spec, HERE, cls.tmp, formats=["svg"],
            filename="materials")

        comparison_spec = load_json(
            os.path.join(HERE, "synthetic_comparison.bar.spec.json"))
        cls.comparison = render_chart(
            comparison_spec, HERE, cls.tmp, formats=["svg"],
            filename="comparison")

        cls.negative = render_chart(
            _negative_grouped_spec(), HERE, cls.tmp, formats=["svg"],
            filename="negative")

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_single_group_materials_geometry_passes(self):
        report = _bar_report(self.materials)
        self.assertEqual(report["status"], "pass")
        self.assertTrue(report["complete"])
        self.assertEqual(report["n_mismatched"], 0)
        self.assertEqual(report["n_checked"], 4)
        self.assertEqual(
            [bar["id"] for bar in report["bars"]],
            ["s0_p0", "s0_p1", "s0_p2", "s0_p3"])
        for bar in report["bars"]:
            self.assertEqual(bar["status"], "pass")
            self.assertLessEqual(bar["deltas"]["width"], report["tolerance"])

    def test_grouped_bars_use_real_offsets(self):
        report = _bar_report(self.comparison)
        self.assertEqual(report["status"], "pass")
        ids = {bar["id"] for bar in report["bars"]}
        self.assertEqual(ids, {"s_a_p0", "s_a_p1", "s_b_p0", "s_b_p1"})
        actual = {bar["id"]: bar["actual"] for bar in report["bars"]}
        # Series B is offset to the right of series A within a category group.
        self.assertLess(actual["s_a_p0"]["x0"], actual["s_b_p0"]["x0"])
        self.assertLess(actual["s_a_p0"]["x1"], actual["s_b_p0"]["x0"])
        for bar in report["bars"]:
            self.assertEqual(bar["status"], "pass")

    def test_grouped_negative_bars_keep_baseline(self):
        report = _bar_report(self.negative)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["n_checked"], 4)
        for bar in report["bars"]:
            self.assertEqual(bar["status"], "pass")
            expected = bar["expected"]
            # A bar always spans a finite width and a non-negative height.
            self.assertGreater(expected["width"], 0.0)
            self.assertGreaterEqual(expected["bottom"], expected["top"])

    def test_moved_bar_with_retained_id_is_detected(self):
        report = _bar_report(self.materials)
        svg_path = self.materials["artifacts"]["svg"]
        with open(svg_path, "r", encoding="utf-8") as handle:
            original = handle.read()

        moved_id = "s0_p1"
        shift = 9.0
        box = _actual_box(report, moved_id)
        mutated = _replace_bar_path_d(original, moved_id, _rect_d(box, shift))
        mutated_path = os.path.join(self.tmp, "materials_mutated.svg")
        with open(mutated_path, "w", encoding="utf-8") as handle:
            handle.write(mutated)

        expected = [dict(bar["expected"], id=bar["id"])
                    for bar in report["bars"]]
        detected = check_expected_svg(mutated_path, expected)
        self.assertEqual(detected["status"], "fail")
        self.assertFalse(detected["complete"])
        failed = sorted(bar["id"] for bar in detected["bars"]
                        if bar["status"] == "fail")
        self.assertEqual(failed, [moved_id])
        for bar in detected["bars"]:
            if bar["id"] != moved_id:
                self.assertEqual(bar["status"], "pass")
        moved = next(bar for bar in detected["bars"]
                     if bar["id"] == moved_id)
        self.assertAlmostEqual(moved["deltas"]["x0"], shift, places=3)
        self.assertAlmostEqual(moved["deltas"]["x1"], shift, places=3)
        self.assertAlmostEqual(moved["deltas"]["width"], 0.0, places=3)

    def test_nonbar_and_missing_svg_are_no_operations(self):
        svg_path = self.materials["artifacts"]["svg"]
        nonbar = check_bar_geometry(
            svg_path, [{"id": "x"}], transform=None, pixel_size=None,
            chart_type="line")
        self.assertEqual(nonbar["status"], "skipped")
        self.assertEqual(nonbar["reason"], "nonbar")

        no_svg = check_bar_geometry(
            os.path.join(self.tmp, "does-not-exist.svg"),
            [{"id": "x"}], transform=None, pixel_size=None, chart_type="bar")
        self.assertEqual(no_svg["status"], "skipped")
        self.assertEqual(no_svg["reason"], "no_svg")


if __name__ == "__main__":
    unittest.main(verbosity=2)
