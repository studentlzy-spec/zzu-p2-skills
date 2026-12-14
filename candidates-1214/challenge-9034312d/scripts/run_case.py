#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_case.py - case.json/task.md -> validated editable SVG + previews + result.json.

Topic: apparatus and technical route. The agent extracts apparatus units, ports,
step order and material/energy flow from the real case; this wrapper only performs
the reproducible build/validate/render/export/result steps and never invents a
graph when none is supplied.
"""
import argparse
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import drawkit  # noqa: E402
import workorder  # noqa: E402

TOPIC = "apparatus_and_technical_route"


def _load(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _actionable(issues, limit=8):
    """Turn validation issues into short, actionable notes (errors first)."""
    out = []
    ordered = sorted(issues or [],
                     key=lambda i: 0 if i.get("severity") == "error" else 1)
    for iss in ordered[:limit]:
        ref = (" [%s]" % iss["ref"]) if iss.get("ref") else ""
        out.append("%s: %s%s" % (iss.get("code"), iss.get("message"), ref))
    if len(issues or []) > limit:
        out.append("... %d more issue(s) in validation.issues/port_audit"
                   % (len(issues) - limit))
    return out


def discover_spec(input_dir, explicit):
    if explicit:
        return _load(explicit), "explicit --spec"
    case_path = os.path.join(input_dir, "case.json")
    if os.path.isfile(case_path):
        case = _load(case_path)
        for key in ("graph_spec", "diagram_spec", "spec", "diagram", "graph"):
            if isinstance(case.get(key), dict) and case[key].get("nodes"):
                return case[key], "case.json:%s" % key
    for p in sorted(glob.glob(os.path.join(input_dir, "*.json"))):
        if os.path.basename(p) == "case.json":
            continue
        try:
            obj = _load(p)
        except Exception:
            continue
        if isinstance(obj, dict) and obj.get("nodes") and obj.get("edges"):
            return obj, os.path.basename(p)
    return None, None


def choose_names(case, args):
    svg, png, pdf = args.svg_name, args.png_name, args.pdf_name
    contract = case.get("output_contract") or {}
    for v in (contract.values() if isinstance(contract,dict) else ()):
        if not isinstance(v, str):
            continue
        low = v.lower()
        if low.endswith(".svg") and not svg:
            svg = os.path.basename(v)
        elif low.endswith(".png") and not png:
            png = os.path.basename(v)
        elif low.endswith(".pdf") and not pdf:
            pdf = os.path.basename(v)
    return svg or "diagram.svg", png or "preview.png", pdf or "preview.pdf"


def main(argv=None):
    ap = argparse.ArgumentParser(description="%s case runner" % TOPIC)
    ap.add_argument("--input", default="/input")
    ap.add_argument("--output", default="/app/output")
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--spec", default=None)
    ap.add_argument("--source-svg", default=None)
    ap.add_argument("--edits", default=None)
    ap.add_argument("--svg-name", default=None)
    ap.add_argument("--png-name", default=None)
    ap.add_argument("--pdf-name", default=None)
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--no-preview", action="store_true")
    ap.add_argument("--summary", default=None)
    ap.add_argument("--expected", default=None,
                    help="hand-transcribed expected work-order checklist JSON "
                         "(optional; read as inert data, never executed)")
    ap.add_argument("--strict", action="store_true",
                    help="also flag spec edges not listed in --expected")
    args = ap.parse_args(argv)

    os.makedirs(args.output, exist_ok=True)
    os.makedirs(args.work, exist_ok=True)
    case_path = os.path.join(args.input, "case.json")
    task_path = os.path.join(args.input, "task.md")
    case = _load(case_path) if os.path.isfile(case_path) else {}
    task_text = _read(task_path) if os.path.isfile(task_path) else ""
    case_id = case.get("case_id") or case.get("id") or os.path.basename(
        os.path.abspath(args.input))
    svg_name, png_name, pdf_name = choose_names(case, args)
    out_svg = os.path.join(args.output, svg_name)
    out_png = os.path.join(args.output, png_name)
    out_pdf = os.path.join(args.output, pdf_name)

    rep, info, exports = {}, {}, {}
    notes, artifacts = [], {}
    status, change = "ok", []
    wrote_source = False
    spec = {}
    wo = None

    if args.source_svg and args.edits:
        with open(args.source_svg, "r", encoding="utf-8", newline="") as f:
            src = f.read()
        edits = _load(args.edits)
        if not isinstance(edits, list):
            edits = edits.get("edits", [])
        new_svg, erep = drawkit.edit_svg(src, edits)
        drawkit._write(out_svg, new_svg, newline="")
        wrote_source = True
        if erep["missing"]:
            status = "partial"
            notes.append("%d edit(s) could not be applied" % len(erep["missing"]))
        info = {"mode": "selective_edit", "applied": erep["applied"],
                "missing": erep["missing"]}
        change.append({"action": "selective_edit", "source": args.source_svg,
                       "applied": erep["applied"], "missing": erep["missing"]})
        if not args.no_preview:
            exports = drawkit.export_svg(out_svg, out_png, out_pdf, dpi=args.dpi)
    else:
        spec, origin = discover_spec(args.input, args.spec)
        if spec:
            rep = drawkit.validate(spec)
            svg, info = drawkit.render_svg(spec)
            drawkit._write(out_svg, svg)
            wrote_source = True
            info["spec_origin"] = origin
            from verify_wires import audit
            try:
                rep["rendered_connections"]=audit(spec,_read(out_svg))
            except (KeyError,IndexError,ValueError,TypeError) as exc:
                rep["rendered_connections"]={"issues":["Readback incomplete: "+str(exc)]}
            if rep["rendered_connections"]["issues"]:
                status="partial"
                notes.extend(rep["rendered_connections"]["issues"])
                rep["ok"]=False
            info["port_audit"] = rep.get("port_audit", {})
            if args.expected:
                expected = _load(args.expected)
                wo = workorder.check(spec, expected, strict=args.strict)
                info["work_order"] = wo
                if wo["status"] == "mismatch":
                    notes.append("work-order check: %d mismatch issue(s)"
                                 % len(wo["issues"]))
                    for iss in wo["issues"][:8]:
                        ref = (" [%s]" % iss["ref"]) if iss.get("ref") else ""
                        notes.append("%s: %s%s" % (iss["code"],
                                                   iss.get("message"), ref))
                    status = "partial"
                elif wo["status"] == "declined":
                    status = "partial"
                    notes.append("work-order check declined: %s"
                                 % wo.get("reason"))
            if not rep["ok"]:
                status = "partial"
                notes.append("validation reported %d error(s)" % rep["errors"])
                notes.extend(_actionable(rep.get("issues")))
            if not args.no_preview:
                exports = drawkit.export_svg(out_svg, out_png, out_pdf, dpi=args.dpi)
                if not exports.get("png") or not exports.get("pdf"):
                    status = "partial" if status == "ok" else status
                    notes.append("preview/PDF missing; see exports.notes")
            change.append({"action": "render", "spec_origin": origin,
                           "tool": "drawkit.py", "version": drawkit.VERSION})
        else:
            status = "partial"
            notes.append("No graph spec found: pass --spec with an agent-built "
                         "spec (see SKILL.md) or a case JSON graph field. No "
                         "apparatus diagram was invented.")

    if args.expected and args.source_svg:
        status = "partial"
        notes.append("External SVG: compare the reviewed work order with the changed elements manually.")
    if wrote_source:
        artifacts.update(editable_source=out_svg, export_svg=out_svg)
        if not exports.get("png") or not exports.get("pdf"):
            status = "partial"
            notes.append("Preview incomplete; see export diagnostics.")
    if exports.get("png"):
        artifacts["export_png"] = out_png
    if exports.get("pdf"):
        artifacts["export_pdf"] = out_pdf
    if spec:
        # Standalone JSON evidence audit of resolved ports/endpoints. This is a
        # helper artifact, not an invented output_contract key.
        requested = (case.get("output_contract") or {}).get("validation_report") if isinstance(case.get("output_contract"),dict) else None
        filename = os.path.basename(requested) if isinstance(requested, str) else ""
        if not filename.lower().endswith(".json") or filename.lower() == "result.json":
            filename = "validation_report.json"
        report_path = os.path.join(args.output, filename)
        report_obj = {"topic": TOPIC, "case_id": case_id, "status": status,
                      "validation": rep, "port_audit": rep.get("port_audit", {})}
        if wo is not None:
            report_obj["work_order"] = wo
        drawkit._write(report_path, json.dumps(
            report_obj, ensure_ascii=False, indent=2))
        artifacts["validation_report"] = report_path
    values = {"editable_source": artifacts.get("editable_source"), "export_svg": artifacts.get("export_svg"),
              "export_png": artifacts.get("export_png"),
              "export_pdf": artifacts.get("export_pdf"),
              "artifacts": artifacts,
              "validation_report": artifacts.get("validation_report"),
              "summary": args.summary or (
                  "Built from a validated graph spec" if rep.get("ok")
                  else "No valid spec / partial build"),
              "sources": case.get("sources") or ((spec or {}).get("citations", []) if isinstance(spec, dict) else []),
              "uncertainty": case.get("uncertainty") if isinstance(
                  case.get("uncertainty"), list) else [],
              "change_record": change}
    values.update(export_artifact={k:v for k,v in artifacts.items() if k.startswith("export_")},
                  content_map={k:spec.get(k,[]) for k in ("nodes","edges","legend")} if spec else info,
                  compliance_checks=dict(validation=rep,exports=exports),exceptions=notes)
    result = drawkit.build_result(case_path if os.path.isfile(case_path) else None,
                                  values, status=status, validation=rep,
                                  notes=notes, case_id=case_id)
    result.update({k:values[k] for k in ("content_map","artifacts","export_artifact","compliance_checks","exceptions")})
    status = result["status"]
    if wo is not None:
        result["work_order"] = wo
    result_path = os.path.join(args.output, "result.json")
    drawkit._write(result_path, json.dumps(result, ensure_ascii=False, indent=2))
    run_log = {
        "topic": TOPIC, "input": os.path.abspath(args.input),
        "case_json_found": os.path.isfile(case_path),
        "task_md_found": os.path.isfile(task_path),
        "task_chars": len(task_text), "case_id": case_id, "status": status,
        "notes": notes, "exports": exports, "artifacts": artifacts,
        "port_audit": rep.get("port_audit", {}), "info": info,
        "result": result_path}
    if wo is not None:
        run_log["work_order"] = wo
    drawkit._write(os.path.join(args.work, "run_log.json"), json.dumps(
        run_log, ensure_ascii=False, indent=2))
    payload = {"topic": TOPIC, "status": status, "result": result_path,
               "artifacts": artifacts, "validation": rep,
               "exports": exports, "notes": notes, "info": info}
    if wo is not None:
        payload["work_order"] = wo
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if status == "ok" else (1 if status == "partial" else 2)


if __name__ == "__main__":
    sys.exit(main())
