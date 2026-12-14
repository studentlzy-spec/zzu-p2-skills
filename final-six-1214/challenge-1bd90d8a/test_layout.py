"""Layout regression tests for the source-value-chart renderer.

These tests use the real shipped CSV/spec fixtures under ``examples/`` and only
write artifacts to temporary directories. They exercise annotation placement,
intervening data/error clearance, fixed-bound rejection and measured category
label rotation; they do not assert any scientific significance.
"""

import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))
EXAMPLES = os.path.join(ROOT, "examples")
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from chartlib.errors import ChartError
from chartlib.render import _plan_comparison_placements, render_chart
from chartlib.source import load_source

try:
    import matplotlib  # noqa: F401
    HAVE_MATPLOTLIB = True
except Exception:
    HAVE_MATPLOTLIB = False


def _load_spec(name):
    with open(os.path.join(EXAMPLES, name), "r", encoding="utf-8-sig") as handle:
        return json.load(handle)


def _load_table(name):
    return load_source({
        "kind": "csv",
        "path": os.path.join(EXAMPLES, name),
        "origin": "shipped synthetic fixture used by layout regression tests",
    })


def _read_text(path):
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


class PlacementTests(unittest.TestCase):
    def test_overlapping_spans_get_distinct_levels(self):
        table = _load_table("synthetic_comparison.csv")
        rows = table.rows
        plot_x = {"s_a": [0.0, 1.0], "s_b": [0.0, 1.0]}
        plot_y = {
            "s_a": [float(rows[0]["response_a"]), float(rows[1]["response_a"])],
            "s_b": [float(rows[0]["response_b"]), float(rows[1]["response_b"])],
        }
        comparisons = [
            {"id": "c1",
             "left": {"series": "s_a", "point_index": 0},
             "right": {"series": "s_b", "point_index": 0}},
            {"id": "c2",
             "left": {"series": "s_a", "point_index": 0},
             "right": {"series": "s_b", "point_index": 0}},
        ]
        placements = _plan_comparison_placements(
            comparisons, plot_x, plot_y, {}, {}, "linear", 1.0, 0.75)

        self.assertEqual([item["comp"]["id"] for item in placements],
                         ["c1", "c2"])
        self.assertNotEqual(round(placements[0]["v"], 9),
                            round(placements[1]["v"], 9))
        # The shared span only includes the alpha pair; its taller member is
        # response_b = 1.40, so both brackets must clear it.
        for placement in placements:
            self.assertGreater(placement["v"], 1.40)

    def test_intervening_taller_data_and_error_is_cleared(self):
        table = _load_table("synthetic_materials.csv")
        rows = table.rows
        plot_x = {"s0": [0.0, 1.0, 2.0, 3.0]}
        plot_y = {
            "s0": [float(rows[index]["band_gap_eV"]) for index in range(4)],
        }
        plot_yerr = {
            "s0": [float(rows[index]["band_gap_err_eV"]) for index in range(4)],
        }
        comparisons = [{
            "id": "skip_beta",
            "left": {"series": "s0", "point_index": 0},
            "right": {"series": "s0", "point_index": 2},
        }]
        placements = _plan_comparison_placements(
            comparisons, plot_x, plot_y, plot_yerr, {}, "linear", 1.0,
            max(plot_y["s0"]) - min(plot_y["s0"]))

        # beta sits between alpha and gamma and is taller than either endpoint,
        # so the bracket must clear beta + its source error (1.45 + 0.04).
        intervening_top = (plot_y["s0"][1] + plot_yerr["s0"][1])
        self.assertGreater(placements[0]["v"], intervening_top)


@unittest.skipUnless(HAVE_MATPLOTLIB, "matplotlib is required for rendering")
class RenderLayoutTests(unittest.TestCase):
    def test_fixed_y_max_rejects_annotation_without_room(self):
        spec = _load_spec("synthetic_materials.bar.spec.json")
        spec["comparisons"] = [{
            "id": "too_high",
            "left": {"series": "s0", "row": 1},
            "right": {"series": "s0", "row": 3},
            "label_from": {"field": "phase", "row": 1},
        }]
        spec["axes"]["y"]["max"] = 1.52
        spec["style"]["formats"] = ["png"]
        with tempfile.TemporaryDirectory() as out_dir:
            with self.assertRaises(ChartError) as caught:
                render_chart(spec, EXAMPLES, out_dir, formats=["png"],
                             filename="bounded")
        self.assertEqual(caught.exception.code, "COMPARISON_AXIS_BOUNDS")

    def test_overlapping_brackets_render_as_separate_native_annotations(self):
        spec = _load_spec("synthetic_comparison.bar.spec.json")
        spec["comparisons"] = [
            {"id": "c1",
             "left": {"series": "s_a", "row": 1},
             "right": {"series": "s_b", "row": 1},
             "label_from": {"field": "comparison_label", "row": 1}},
            {"id": "c2",
             "left": {"series": "s_a", "row": 2},
             "right": {"series": "s_b", "row": 2},
             "label_from": {"field": "comparison_label", "row": 2}},
            {"id": "c_dup",
             "left": {"series": "s_a", "row": 1},
             "right": {"series": "s_b", "row": 1},
             "label_from": {"field": "comparison_label", "row": 1}},
            {"id": "c_wide",
             "left": {"series": "s_a", "row": 1},
             "right": {"series": "s_b", "row": 2},
             "label_from": {"field": "comparison_label", "row": 2}},
        ]
        spec["style"]["formats"] = ["svg", "png"]
        with tempfile.TemporaryDirectory() as out_dir:
            manifest = render_chart(spec, EXAMPLES, out_dir,
                                    formats=["svg", "png"],
                                    filename="multi")
            svg = _read_text(manifest["artifacts"]["svg"])

        self.assertEqual(len(manifest["comparisons"]), 4)
        for comp_id in ("c1", "c2", "c_dup", "c_wide"):
            self.assertIn(f"annotation_{comp_id}_bracket", svg)
            self.assertIn(f"annotation_{comp_id}_label", svg)
        # All literal labels remain native SVG text.
        for label in ("alpha A vs B", "beta A vs B"):
            self.assertIn(label, svg)

    def test_log_axis_comparison_clears_intervening_error_extents(self):
        spec = _load_spec("synthetic_physics.line.spec.json")
        spec["axes"]["y"]["scale"] = "log"
        spec["comparisons"] = [{
            "id": "log_span",
            "left": {"series": "s0", "row": 1},
            "right": {"series": "s0", "row": 5},
            "label_from": {"field": "temperature_K", "row": 1},
        }]
        spec["style"]["formats"] = ["svg", "png"]
        with tempfile.TemporaryDirectory() as out_dir:
            manifest = render_chart(spec, EXAMPLES, out_dir,
                                    formats=["svg", "png"],
                                    filename="logcmp")
            svg = _read_text(manifest["artifacts"]["svg"])
        self.assertIn("annotation_log_span_bracket", svg)
        self.assertIn("annotation_log_span_label", svg)

    def test_crowded_category_labels_are_rotated_after_measurement(self):
        spec = _load_spec("synthetic_materials.bar.spec.json")
        # A deliberately cramped layout forces measured crowding using the
        # real alpha/beta/gamma/delta fixture categories.
        spec["style"].update({
            "figure_width_in": 1.6,
            "figure_height_in": 2.2,
            "font_size": 14.0,
            "formats": ["svg"],
        })
        with tempfile.TemporaryDirectory() as out_dir:
            manifest = render_chart(spec, EXAMPLES, out_dir,
                                    formats=["svg"], filename="crowded")
            svg = _read_text(manifest["artifacts"]["svg"])
        self.assertIn("rotate(", svg)


if __name__ == "__main__":
    unittest.main()
