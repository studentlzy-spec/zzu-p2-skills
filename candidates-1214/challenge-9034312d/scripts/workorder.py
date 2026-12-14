#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""workorder.py - optional independent work-order check for non-sensitive diagrams.

Compares a rendered diagram *spec* against a compact, hand-transcribed expected
checklist (``--expected``) holding required/forbidden part IDs, directed edges
with exact ``from``/``to``/``rel``/``from_port``/``to_port``, node step order and
parallel branches. It is deliberately independent of the spec's own validation:
a spec that passes ``drawkit.validate`` can still fail this check.

Design rules:
- **Data only.** The expected JSON is read as inert data. It is never executed,
  evaluated, shelled out, or treated as a command.
- **Additive and optional.** With no expected checklist the check *declines to
  certify* (geometry unknown) and never alters existing run status, API or
  artifacts.
- **Traceable.** Every checklist expectation may carry a ``source`` locator,
  which is retained verbatim on any issue it raises.
- **Strict.** ``strict=True`` additionally reports any spec edge that the
  checklist does not list.

Standard library only; no network; no external data.
"""
import argparse
import json
import os
import sys

VERSION = "1.0.0"

# Checklist section names that mean "there is something to certify".
_CHECK_KEYS = ("required_parts", "forbidden_parts", "edges", "steps",
               "parallel_branches")


def _issue(code, message, ref=None, source=None):
    return {"code": code, "severity": "error", "message": message,
            "ref": ref, "source": source}


def _declined(reason, strict):
    return {"status": "declined", "certified": False, "strict": bool(strict),
            "reason": reason, "issues": [], "counts": {}}


def _part(entry):
    """Accept a bare id string or {"id": ..., "source": ...}."""
    if isinstance(entry, str):
        return entry, None
    if isinstance(entry, dict):
        return entry.get("id"), entry.get("source")
    return None, None


def _branch(entry):
    """Accept {"from": id, "to": [...], "source": loc} or [id, [..]]."""
    if isinstance(entry, dict):
        return entry.get("from"), list(entry.get("to") or []), entry.get("source")
    if isinstance(entry, (list, tuple)) and len(entry) == 2:
        return entry[0], list(entry[1] or []), None
    return None, [], None


def _step(entry):
    """Accept an int or {"value": int, "source": loc}."""
    if isinstance(entry, dict):
        return entry.get("value", entry.get("step")), entry.get("source")
    return entry, None


def _matches(spec_edge, expected_edge):
    """Exact directed endpoint match plus any declared rel/port constraints."""
    if spec_edge.get("from") != expected_edge.get("from") or \
            spec_edge.get("to") != expected_edge.get("to"):
        return False
    for key in ("rel", "from_port", "to_port"):
        if expected_edge.get(key) is not None and \
                spec_edge.get(key) != expected_edge.get(key):
            return False
    return True


def check(spec, expected, strict=False):
    """Confront ``spec`` with ``expected`` and return a JSON-serializable report."""
    strict = bool(strict)
    if not expected or not isinstance(expected, dict):
        return _declined("no expected checklist supplied; geometry unknown", strict)
    if not any(expected.get(key) for key in _CHECK_KEYS):
        return _declined("expected checklist has no checks; geometry unknown", strict)

    spec = spec or {}
    nodes = [n for n in (spec.get("nodes") or []) if isinstance(n, dict)]
    edges = [e for e in (spec.get("edges") or []) if isinstance(e, dict)]
    if not nodes:
        return _declined("spec has no nodes; geometry unknown", strict)

    idset = set(n.get("id") for n in nodes)
    by_id = dict((n.get("id"), n) for n in nodes)
    issues = []

    # Required / forbidden part ids.
    for entry in expected.get("required_parts") or []:
        pid, src = _part(entry)
        if pid is not None and pid not in idset:
            issues.append(_issue("E_WO_MISSING_PART",
                                 "required part '%s' absent from diagram" % pid,
                                 pid, src))
    for entry in expected.get("forbidden_parts") or []:
        pid, src = _part(entry)
        if pid is not None and pid in idset:
            issues.append(_issue("E_WO_FORBIDDEN_PART",
                                 "forbidden part '%s' present in diagram" % pid,
                                 pid, src))

    # Directed edges with exact from/to/rel/from_port/to_port.
    matched = set()
    for ex in expected.get("edges") or []:
        if not isinstance(ex, dict):
            continue
        src = ex.get("source")
        eid = ex.get("id") or "%s->%s" % (ex.get("from"), ex.get("to"))
        hits = [i for i, e in enumerate(edges) if i not in matched and _matches(e, ex)]
        if hits:
            matched.add(hits[0])
            continue
        same = [i for i, e in enumerate(edges)
                if e.get("from") == ex.get("to") and e.get("to") == ex.get("from")]
        reversed_ = [i for i, e in enumerate(edges)
                     if e.get("from") == ex.get("from") and e.get("to") == ex.get("to")]
        if reversed_:
            matched.update(reversed_)
            issues.append(_issue(
                "E_WO_WRONG_CONNECTOR",
                "edge %s exists %s->%s but rel/from_port/to_port do not match the "
                "checklist" % (eid, ex.get("from"), ex.get("to")), eid, src))
        elif same:
            matched.update(same)
            issues.append(_issue(
                "E_WO_REVERSED_EDGE",
                "edge %s is drawn %s->%s; checklist expects %s->%s"
                % (eid, ex.get("to"), ex.get("from"), ex.get("from"), ex.get("to")),
                eid, src))
        else:
            issues.append(_issue(
                "E_WO_MISSING_EDGE",
                "expected edge %s (%s->%s) absent" % (eid, ex.get("from"), ex.get("to")),
                eid, src))

    # Parallel branches: every declared target of the source must be present.
    # Edges accounted for here are marked matched so strict does not double-flag
    # a branch that was declared through parallel_branches instead of edges.
    reported = set()
    for entry in expected.get("parallel_branches") or []:
        src_id, targets, srcloc = _branch(entry)
        if src_id is None:
            continue
        for target in targets:
            if (src_id, target) in reported:
                continue
            reported.add((src_id, target))
            hits = [i for i, e in enumerate(edges)
                    if e.get("from") == src_id and e.get("to") == target]
            if hits:
                matched.update(hits)
            else:
                issues.append(_issue(
                    "E_WO_MISSING_BRANCH",
                    "branch %s->%s missing from diagram" % (src_id, target),
                    "%s->%s" % (src_id, target), srcloc))

    # Node step order. Accept either {"id": step} or [{"id": ..., "value": ...}].
    steps = expected.get("steps")
    if isinstance(steps, dict):
        step_items = list(steps.items())
    elif isinstance(steps, list):
        step_items = [(e.get("id"), e) for e in steps if isinstance(e, dict)]
    else:
        step_items = []
    for pid, entry in step_items:
        want, srcloc = _step(entry)
        node = by_id.get(pid)
        if node is None:
            issues.append(_issue("E_WO_MISSING_STEP", "no node for step "+str(pid),pid,srcloc))
            continue
        got = node.get("step")
        if want is not None and got != want:
            issues.append(_issue(
                "E_WO_STEP_MISMATCH",
                "part '%s' has step %r; checklist expects %r" % (pid, got, want),
                pid, srcloc))

    # Strict: any spec edge the checklist does not account for.
    if strict:
        for i, e in enumerate(edges):
            if i in matched:
                continue
            eid = e.get("id") or "%s->%s" % (e.get("from"), e.get("to"))
            issues.append(_issue(
                "E_WO_EXTRA_EDGE",
                "edge %s (%s->%s) is not listed in the checklist"
                % (eid, e.get("from"), e.get("to")), eid, e.get("evidence")))

    certified = not issues
    return {"status": "certified" if certified else "mismatch",
            "certified": certified, "strict": strict,
            "expected_source": expected.get("source") or expected.get("work_order"),
            "issues": issues,
            "counts": {"nodes": len(nodes), "spec_edges": len(edges),
                       "expected_edges": len(expected.get("edges") or []),
                       "issues": len(issues)}}


# ---- CLI (read-only, for tests and manual review) -------------------------- #
def main(argv=None):
    ap = argparse.ArgumentParser(description="independent work-order check v%s"
                                             % VERSION)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--expected", required=True)
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args(argv)
    with open(args.spec, "r", encoding="utf-8") as f:
        spec = json.load(f)
    with open(args.expected, "r", encoding="utf-8") as f:
        expected = json.load(f)
    report = check(spec, expected, strict=args.strict)
    if args.spec:
        report = dict(report, spec=os.path.basename(args.spec),
                      expected=os.path.basename(args.expected))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["certified"] else 1


if __name__ == "__main__":
    sys.exit(main())
