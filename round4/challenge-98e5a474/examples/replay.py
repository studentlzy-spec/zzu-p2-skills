"""End-to-end replay of the editable-schematic toolkit on synthetic data only.

Wires the real scripts together on the synthetic ``examples/scene.json`` contract:

    scene.py (create) -> scene-audit.json
    bindings.py (check the new SVG against its generated ledger)
    deliver.py (SVG + PDF + PNG + audit)
    finish.py (join a synthetic case contract to the real artifacts)

It then exercises one unique-id minimal text edit (frozen original + untouched
siblings) and three negative cases: missing node ref, duplicate edit target id,
and an overly long edge label. Every status and file content produced by the
scripts is re-opened and asserted, so a false "0" exit cannot pass silently.

Synthetic inputs only. No network, no platform inputs, no environment tricks.
Outputs live in a throw-away temp directory unless ``--work`` is given to keep
them for inspection.

    py -3 -B examples/replay.py [--work DIR]
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree as E

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
EXAMPLE = ROOT / "examples" / "scene.json"

EDGE_LABELS = ["Send 8 min", "Return 6 min"]
EDIT_ID = "label-a-0"
EDIT_BEFORE = "Draft"
EDIT_AFTER = "Draft v2"
LONG_LABEL = "Not enough room " * 26


class ReplayError(Exception):
    pass


def check(cond, msg):
    if not cond:
        raise ReplayError(msg)


def run(script, *args, expect=None):
    """Invoke a real script. ``expect`` pins the exact exit code; otherwise only
    an unexpected crash (not 0/1) is fatal."""
    cmd = [sys.executable, "-B", "-X", "utf8",
           str(SCRIPTS / (script + ".py")), *map(str, args)]
    cp = subprocess.run(cmd, capture_output=True, encoding="utf-8", timeout=180)
    if expect is not None:
        check(cp.returncode == expect,
              "%s exit %s != %s\nSTDOUT:%s\nSTDERR:%s"
              % (script, cp.returncode, expect, cp.stdout[-700:], cp.stderr[-700:]))
    elif cp.returncode not in (0, 1):
        check(False, "%s crashed rc=%s\n%s" % (script, cp.returncode, cp.stderr[-700:]))
    return cp


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def dump(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    return Path(path)


def text_nodes(svg_path):
    """Text values of every <text> element, so edits can be checked element-wise."""
    root = E.parse(str(svg_path)).getroot()
    out = []
    for el in root.iter():
        if isinstance(el.tag, str) and el.tag.split("}")[-1] == "text":
            out.append(el.text or "")
    return out


def happy_path(root):
    """create -> bindings/scene-audit -> deliver PDF/PNG -> finish."""
    plan = load(EXAMPLE)
    check([e["id"] for e in plan["edges"]] == ["ac", "ca"], "unexpected synthetic edges")
    for edge, label in zip(plan["edges"], EDGE_LABELS):
        edge["label"] = label
    plan_path = dump(root / "plan.json", plan)

    # --- create ---------------------------------------------------------
    draft = root / "draft"
    run("scene", plan_path, draft, expect=0)
    check((draft / "scene.svg").is_file(), "scene.svg missing")
    check((draft / "scene-audit.json").is_file(), "scene-audit.json missing")
    check((draft / "links.json").is_file(), "links.json missing")

    audit = load(draft / "scene-audit.json")
    check(audit["status"] == "ok", "scene status not ok: %s" % audit["issues"])
    check(audit["issues"] == [], "scene reported issues: %s" % audit["issues"])
    check(set(audit["refs"]) == {"a", "b", "c", "ac", "ca"}, "scene refs incomplete")
    check(all(audit["refs"][k] for k in audit["refs"]), "scene refs contain blanks")
    check(set(audit["routes"]) == {"ac", "ca"}, "scene routes incomplete")
    check(all(v for v in audit["routes"].values()), "scene route empty")
    check([r["status"] for r in audit["labels"]] == ["placed", "placed"],
          "scene labels not both placed: %s" % audit["labels"])
    check(all(r["rect"] for r in audit["labels"]), "placed label lacks a rect")
    texts = text_nodes(draft / "scene.svg")
    for label in EDGE_LABELS + ["Draft", "Reference", "Review"]:
        check(label in texts, "scene.svg missing editable text %r" % label)

    # --- bindings (new build, no before/edits) --------------------------
    bind_new = draft / "bindings.json"
    run("bindings", draft / "scene.svg", draft / "links.json", bind_new, expect=0)
    binding = load(bind_new)
    check(binding["status"] == "ok", "new-build bindings not ok: %s" % binding["issues"])
    check(binding["issues"] == [], "new-build bindings issues: %s" % binding["issues"])
    check(all(r["found"] for r in binding["elements"]), "bindings could not locate an element")
    check(binding["before_sha256"] is None, "new build should not record a before hash")

    # --- deliver --------------------------------------------------------
    out = root / "out"
    run("deliver", draft / "scene.svg", out, "--stem", "figure", "--dpi", "150", expect=0)
    for name in ("figure.svg", "figure.png", "figure.pdf", "figure.audit.json"):
        check((out / name).is_file(), "deliver output missing: %s" % name)
    daudit = load(out / "figure.audit.json")
    check(daudit["status"] == "ok", "deliver status not ok: %s" % daudit["issues"])
    check(daudit["issues"] == [], "deliver issues: %s" % daudit["issues"])
    check(daudit["applied_ids"] == [], "unexpected edits applied on create")
    dims = daudit["dimensions"]
    check(dims["png"] and dims["png"]["pixels"] == dims["target_png_px"],
          "PNG pixel size mismatch: %s" % dims["png"])
    check(dims["pdf"] and dims["pdf"]["pages"] == 1, "PDF is not one page")
    check(abs(dims["pdf"]["pt"][0] - dims["svg_pt"][0]) <= 0.51
          and abs(dims["pdf"]["pt"][1] - dims["svg_pt"][1]) <= 0.51,
          "PDF page size off target: %s" % dims["pdf"])
    check(any("Arial" in f for f in daudit["fonts"]), "expected Arial in fonts: %s" % daudit["fonts"])

    # --- finish against a synthetic contract ----------------------------
    case = {
        "case_id": "synthetic-replay-001",
        "output_contract": {
            "editable_source": {"type": "string"},
            "pdf": {"type": "string"},
            "png": {"type": "string"},
            "audit": {"type": "string"},
            "figure_count": {"type": "integer"},
            "legend_kinds": {"type": "array", "minItems": 2, "items": {"type": "string"}},
        },
    }
    report = {
        "kind": "drawing",
        "status": "ok",
        "summary": "Synthetic replay of the editable-schematic toolkit.",
        "files": {
            "editable_source": "figure.svg",
            "pdf": "figure.pdf",
            "png": "figure.png",
            "audit": "figure.audit.json",
        },
        "fields": {"figure_count": 1, "legend_kinds": ["arrow", "dashed"]},
        "sources": ["examples/scene.json (synthetic example)"],
        "evidence": [{"target": "edge-ac", "ref": "examples/scene.json edge ac"}],
        "change_record": ["No edits in the create pass; figure built from plan.json with explicit example labels."],
        "uncertainty": [],
        "visual_review": ["Automated synthetic fixture only. Human visual review not run by this example."],
        "issues": [],
    }
    case_path = dump(root / "case.json", case)
    report_path = dump(root / "report.json", report)
    run("finish", case_path, report_path, out, expect=0)
    result = load(out / "result.json")
    check(result["status"] == "ok", "finish status not ok: %s" % result["partial_notes"])
    check(result["case_id"] == "synthetic-replay-001", "finish lost the case_id")
    check(result.get("figure_count") == 1, "finish dropped figure_count")
    check(result.get("legend_kinds") == ["arrow", "dashed"], "finish dropped legend_kinds")
    check(result.get("editable_source") == "figure.svg", "finish dropped editable_source role")
    check((out / "result.json").read_text(encoding="utf-8-sig").strip() != "",
          "result.json is empty")
    return draft, out


def edit_path(root, draft):
    """Unique-id minimal text edit: original frozen, siblings untouched."""
    original_bytes = (draft / "scene.svg").read_bytes()

    # One change on a unique text id; every other element must stay identical.
    edits = dump(root / "edits.json", [{"id": EDIT_ID, "text": EDIT_AFTER}])
    edited = root / "edited"
    run("deliver", draft / "scene.svg", edited, "--stem", "edited", "--dpi", "150",
        "--edits", edits, expect=0)
    check((edited / "edited.svg").is_file(), "edited.svg missing")
    eaudit = load(edited / "edited.audit.json")
    check(eaudit["status"] == "ok", "edited deliver not ok: %s" % eaudit["issues"])
    check(eaudit["applied_ids"] == [EDIT_ID], "edit applied to wrong ids: %s" % eaudit["applied_ids"])

    edited_texts = text_nodes(edited / "edited.svg")
    check(EDIT_AFTER in edited_texts, "edited text missing from edited.svg")
    check(EDIT_BEFORE not in edited_texts, "old text still present as its own node")
    for sibling in ["Reference", "Review", "Send 8 min", "Return 6 min"]:
        check(sibling in edited_texts, "sibling text lost after edit: %r" % sibling)

    # The pre-edit source must be byte-identical (frozen original).
    check((draft / "scene.svg").read_bytes() == original_bytes,
          "source scene.svg changed during edit delivery")

    # bindings with --before/--edits must see exactly the one requested change.
    ledger = load(draft / "links.json")
    for row in ledger:
        if row.get("id") == EDIT_ID:
            row["text"] = EDIT_AFTER
    edited_ledger = dump(root / "edited-links.json", ledger)
    eb = edited / "bindings.json"
    run("bindings", edited / "edited.svg", edited_ledger, eb,
        "--before", draft / "scene.svg", "--edits", edits, expect=0)
    scope = load(eb)
    check(scope["status"] == "ok", "edit-scope bindings not ok: %s" % scope["issues"])
    check(scope["issues"] == [], "edit-scope issues: %s" % scope["issues"])
    check(len(scope["changes"]) == 1, "expected exactly one change, got %s" % scope["changes"])
    change = scope["changes"][0]
    check(change.get("field") == "text" and change.get("before") == EDIT_BEFORE
          and change.get("after") == EDIT_AFTER and change.get("id") == EDIT_ID,
          "unexpected change record: %s" % change)
    return edited


def negatives(root, draft):
    # 1) missing ref -> scene must report partial (exit 1), not a false ok.
    broken = load(EXAMPLE)
    for node in broken["nodes"]:
        if node["id"] == "b":
            node.pop("ref", None)
    broken_path = dump(root / "broken-ref.json", broken)
    cp = run("scene", broken_path, root / "broken", expect=1)
    ba = load(root / "broken" / "scene-audit.json")
    check(ba["status"] == "partial", "missing ref not marked partial")
    check(any(i.startswith("Missing source") for i in ba["issues"]),
          "missing ref not reported: %s" % ba["issues"])
    check("Missing source" in cp.stdout, "missing ref issue not surfaced on stdout")

    # 2) duplicate edit target id -> deliver must refuse (exit 2).
    dup = dump(root / "dup-edits.json",
               [{"id": EDIT_ID, "text": "X"}, {"id": EDIT_ID, "text": "Y"}])
    cp = run("deliver", draft / "scene.svg", root / "dup-out", "--stem", "dup",
             "--dpi", "120", "--edits", dup, expect=2)
    check((("duplicate change target" in cp.stderr) or ("duplicate change target" in cp.stdout)),
          "duplicate target id not rejected clearly: %s" % (cp.stderr or cp.stdout))

    # 3) overly long edge label -> scene keeps the text in the audit as partial.
    wide = load(EXAMPLE)
    for edge, label in zip(wide["edges"], EDGE_LABELS):
        edge["label"] = label
    wide["edges"][0]["label"] = LONG_LABEL
    wide_path = dump(root / "wide.json", wide)
    run("scene", wide_path, root / "wide", expect=1)
    wa = load(root / "wide" / "scene-audit.json")
    check(wa["status"] == "partial", "long label not marked partial")
    rec = next((r for r in wa["labels"] if r["edge"] == "ac"), None)
    check(rec is not None and rec["status"] == "partial" and rec["text"] == LONG_LABEL.strip(),
          "long label text not preserved verbatim in audit: %s" % rec)
    check(any(i.startswith("Label partial") for i in wa["issues"]),
          "long label issue missing: %s" % wa["issues"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=None,
                        help="keep outputs under this directory for inspection")
    args = parser.parse_args(argv)

    keep = args.work is not None
    if keep:
        args.work.mkdir(parents=True, exist_ok=True)
        root = Path(tempfile.mkdtemp(prefix="replay-", dir=str(args.work)))
    else:
        root = Path(tempfile.mkdtemp(prefix="replay-"))
    try:
        draft, out = happy_path(root)
        edited = edit_path(root, draft)
        negatives(root, draft)
        print("replay: create=%s deliver=%s edited=%s finish=%s"
              % (draft, out, edited, out / "result.json"))
        print("PASS")
        return 0
    except ReplayError as exc:
        print("replay: FAIL: %s" % exc, file=sys.stderr)
        return 1
    finally:
        if keep:
            print("replay: kept outputs under %s" % root)
        else:
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
