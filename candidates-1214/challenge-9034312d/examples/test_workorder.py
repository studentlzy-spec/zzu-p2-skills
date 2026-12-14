#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_workorder.py - independent checks on the work-order checker.

Synthetic, generic educational workflow (archive -> index -> read). No apparatus
content and no rendering: each test confronts a hand-built spec/expected dict
directly against ``workorder.check``, so required/forbidden node ids, exact
endpoints and ports, step order and strict extra edges are all verified
independently of the diagram renderer.

Run either:
    py -3 examples/test_workorder.py
    python3 -m unittest discover -s examples
"""
import copy
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import workorder  # noqa: E402


def generic_spec():
    """A minimal, generic archive -> index -> read workflow."""
    return {
        "title": "Archive / index / read",
        "nodes": [
            {"id": "ARCHIVE", "label": "1. Archive deposit", "step": 1,
             "ports": [{"id": "IN", "direction": "in"},
                       {"id": "OUT", "direction": "out"}]},
            {"id": "INDEX", "label": "2. Build index", "step": 2,
             "ports": [{"id": "IN", "direction": "in"},
                       {"id": "OUT", "direction": "out"}]},
            {"id": "READ", "label": "3. Serve reader", "step": 3,
             "ports": [{"id": "IN", "direction": "in"}]},
        ],
        "edges": [
            {"id": "E1", "from": "ARCHIVE", "to": "INDEX",
             "from_port": "OUT", "to_port": "IN", "rel": "sequence"},
            {"id": "E2", "from": "INDEX", "to": "READ",
             "from_port": "OUT", "to_port": "IN", "rel": "sequence"},
        ],
    }


def generic_expected():
    """Hand-transcribed checklist matching generic_spec()."""
    return {
        "work_order": "WO-1",
        "required_parts": ["ARCHIVE", "INDEX", "READ"],
        "forbidden_parts": ["DELETE"],
        "edges": [
            {"from": "ARCHIVE", "to": "INDEX", "rel": "sequence",
             "from_port": "OUT", "to_port": "IN"},
            {"from": "INDEX", "to": "READ", "rel": "sequence",
             "from_port": "OUT", "to_port": "IN"},
        ],
        "steps": {"ARCHIVE": 1, "INDEX": 2, "READ": 3},
    }


def codes(report):
    return [i["code"] for i in report["issues"]]


class WorkOrderCheck(unittest.TestCase):
    def test_certified_when_spec_matches(self):
        rep = workorder.check(generic_spec(), generic_expected())
        self.assertEqual(rep["status"], "certified")
        self.assertTrue(rep["certified"])
        self.assertEqual(rep["issues"], [])

    def test_missing_required_part(self):
        spec = generic_spec()
        spec["nodes"] = [n for n in spec["nodes"] if n["id"] != "INDEX"]
        rep = workorder.check(spec, generic_expected())
        self.assertIn("E_WO_MISSING_PART", codes(rep))
        self.assertFalse(rep["certified"])

    def test_forbidden_part_present(self):
        spec = generic_spec()
        spec["nodes"].append({"id": "DELETE", "label": "purge"})
        rep = workorder.check(spec, generic_expected())
        self.assertIn("E_WO_FORBIDDEN_PART", codes(rep))

    def test_exact_endpoints_reversed_edge(self):
        expected = generic_expected()
        expected["edges"][0].update({"from": "INDEX", "to": "ARCHIVE"})
        rep = workorder.check(generic_spec(), expected)
        self.assertIn("E_WO_REVERSED_EDGE", codes(rep))

    def test_exact_port_mismatch(self):
        expected = generic_expected()
        expected["edges"][0]["from_port"] = "WRONG"
        rep = workorder.check(generic_spec(), expected)
        self.assertIn("E_WO_WRONG_CONNECTOR", codes(rep))

    def test_missing_edge(self):
        spec = generic_spec()
        spec["edges"] = spec["edges"][:1]  # drop the INDEX->READ edge
        rep = workorder.check(spec, generic_expected())
        self.assertIn("E_WO_MISSING_EDGE", codes(rep))

    def test_step_order_mismatch(self):
        expected = generic_expected()
        expected["steps"]["INDEX"] = 4
        rep = workorder.check(generic_spec(), expected)
        self.assertIn("E_WO_STEP_MISMATCH", codes(rep))

    def test_steps_accepts_list_of_entries(self):
        expected = generic_expected()
        expected["steps"] = [{"id": "ARCHIVE", "value": 1},
                             {"id": "INDEX", "value": 2},
                             {"id": "READ", "value": 3}]
        rep = workorder.check(generic_spec(), expected)
        self.assertTrue(rep["certified"])

    def test_strict_flags_unlisted_edge(self):
        spec = generic_spec()
        spec["edges"].append({"id": "E3", "from": "ARCHIVE", "to": "READ",
                              "rel": "sequence"})
        self.assertNotIn("E_WO_EXTRA_EDGE",
                         codes(workorder.check(spec, generic_expected())))
        strict = workorder.check(spec, generic_expected(), strict=True)
        self.assertIn("E_WO_EXTRA_EDGE", codes(strict))

    def test_parallel_branches_accounted_for_in_strict(self):
        expected = generic_expected()
        del expected["edges"]
        expected["parallel_branches"] = [{"from": "ARCHIVE", "to": ["INDEX"]},
                                         {"from": "INDEX", "to": ["READ"]}]
        rep = workorder.check(generic_spec(), expected, strict=True)
        self.assertTrue(rep["certified"], rep["issues"])

    def test_declines_without_expected(self):
        rep = workorder.check(generic_spec(), None)
        self.assertEqual(rep["status"], "declined")
        self.assertFalse(rep["certified"])

    def test_declines_without_any_checks(self):
        rep = workorder.check(generic_spec(), {"source": "x"})
        self.assertEqual(rep["status"], "declined")

    def test_declines_without_nodes(self):
        rep = workorder.check({"nodes": []}, generic_expected())
        self.assertEqual(rep["status"], "declined")

    def test_check_does_not_mutate_inputs(self):
        spec, expected = generic_spec(), generic_expected()
        spec_before, expected_before = copy.deepcopy(spec), copy.deepcopy(expected)
        workorder.check(spec, expected, strict=True)
        self.assertEqual(spec, spec_before)
        self.assertEqual(expected, expected_before)


if __name__ == "__main__":
    unittest.main(verbosity=2)
