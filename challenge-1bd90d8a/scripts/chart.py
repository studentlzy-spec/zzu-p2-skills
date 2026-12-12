#!/usr/bin/env python3
"""Evidence-first chart builder: tidy CSV -> editable SVG/PDF/PNG + audit.

Usage: python chart.py spec.json output_dir
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, re, sys
import xml.etree.ElementTree as ET
from pathlib import Path

VERSION = "1.1.0"
KINDS, SCALES = {"line", "scatter", "bar"}, {"linear", "log"}
ERROR_TYPES = {"sd", "sem", "ci95", "range", "unknown", ""}
MISSING = {"", "na", "n/a", "nan", "null", "none", "."}
X_MODES = {"auto", "numeric", "categorical"}
PALETTE = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#F0E442", "#111111"]
MARKERS = {"o", "s", "^", "D", "v", "X"}
LINESTYLES = {"-", "--", ":", "-."}
HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")
MIN_PAGE_MM, MAX_PAGE_MM = 10.0, 2000.0
MIN_FONT_PT, MAX_FONT_PT = 4.0, 72.0

def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()

def is_blank(value):
    return value is None or str(value).strip() == ""

def can_float(value):
    try:
        float(str(value).strip()); return True
    except (TypeError, ValueError):
        return False

def number(value):
    if value is None or str(value).strip().lower() in MISSING:
        return None
    try:
        result = float(str(value).strip())
    except ValueError:
        return None
    return result if math.isfinite(result) else None

def x_missing_reason(value):
    """Return 'missing_x'/'nonfinite_x' for a recognized missing/non-finite x
    token, else None. Used only by automatic/numeric x resolution so those
    tokens never become coordinates or categories."""
    if is_blank(value):
        return "missing_x"
    token = str(value).strip().lower()
    if token in MISSING:
        return "missing_x"
    try:
        return None if math.isfinite(float(token)) else "nonfinite_x"
    except ValueError:
        return None

def append_unit(label, unit):
    label = str(label)
    if is_blank(unit) or label.endswith(("("+str(unit).strip()+")","["+str(unit).strip()+"]")):
        return label
    return f"{label} ({str(unit).strip()})"

def write_audit(outdir, audit):
    outdir.mkdir(parents=True, exist_ok=True)
    path = outdir / "chart-audit.json"
    path.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path

def finish(outdir, audit, status, messages):
    audit["status"] = status
    if messages:
        audit.setdefault("errors", []).extend(messages)
    write_audit(outdir, audit)
    for message in messages:
        print(f"ERROR: {message}", file=sys.stderr)
    return 1 if status == "failed" else 0

def note(target, row, series, column, reason, raw=None):
    entry = {"row": row, "series": series, "column": column, "reason": reason}
    if raw is not None:
        entry["raw"] = raw
    target.append(entry)

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec")
    parser.add_argument("output_dir")
    args = parser.parse_args(argv)
    spec_path, outdir = Path(args.spec).resolve(), Path(args.output_dir).resolve()
    outdir.mkdir(parents=True,exist_ok=True)
    audit = {
        "schema_version": VERSION, "status": "failed", "source": {}, "spec_path": str(spec_path),
        "spec": {}, "mapping": {}, "series": [], "exclusions": [], "omissions": [], "unresolved": [],
        "warnings": [], "validation": {}, "outputs": {}, "fonts": {}, "checks": {},
    }
    try:
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        if not isinstance(spec, dict):
            raise ValueError("top-level JSON must be an object")
    except Exception as exc:
        return finish(outdir, audit, "failed", [f"cannot read spec: {exc}"])
    audit["spec"] = spec
    fatal, csv_field, xcol = [], spec.get("csv"), spec.get("x")
    if not isinstance(csv_field, str) or not csv_field.strip():
        fatal.append("spec.csv must be a non-empty string")
    if not isinstance(xcol, str) or not xcol.strip():
        fatal.append("spec.x must be a non-empty column name")
    for key in ("xlabel", "ylabel"):
        if not isinstance(spec.get(key), str):
            fatal.append(f"spec.{key} must be a string")
    raw_series = spec.get("series")
    if not isinstance(raw_series, list) or not raw_series:
        fatal.append("spec.series must be a non-empty list"); raw_series = []
    kind, yscale, dpi = spec.get("kind", "line"), spec.get("yscale", "linear"), spec.get("dpi", 150)
    x_requested = spec.get("x_type", "auto")
    if not isinstance(x_requested, str) or x_requested.strip().lower() not in X_MODES:
        fatal.append(f"spec.x_type must be one of {sorted(X_MODES)}")
    else:
        x_requested = x_requested.strip().lower()
    if kind not in KINDS:
        fatal.append(f"spec.kind must be one of {sorted(KINDS)}")
    if yscale not in SCALES:
        fatal.append(f"spec.yscale must be one of {sorted(SCALES)}")
    elif kind == "bar" and yscale == "log":
        fatal.append("bar charts cannot use a log y-axis: log bars have no valid zero baseline")
    if isinstance(dpi, bool) or not isinstance(dpi, int) or not 50 <= dpi <= 1200:
        fatal.append("spec.dpi must be an integer between 50 and 1200")
    legend_setting = spec.get("legend")
    if legend_setting is not None and not isinstance(legend_setting, bool):
        fatal.append("spec.legend must be a boolean")
    font_family = spec.get("font_family")
    if font_family is not None and (not isinstance(font_family, str) or not font_family.strip()):
        fatal.append("spec.font_family must be a non-empty string")
    font_size_pt = spec.get("font_size_pt")
    if font_size_pt is not None:
        if (isinstance(font_size_pt, bool) or not isinstance(font_size_pt, (int, float))
                or not math.isfinite(float(font_size_pt))
                or not MIN_FONT_PT <= float(font_size_pt) <= MAX_FONT_PT):
            fatal.append(f"spec.font_size_pt must be a number between {MIN_FONT_PT:g} and {MAX_FONT_PT:g}")
    page_source = "figsize" if "figsize" in spec else "default"
    size=spec.get("figsize",[6.4,4.2])
    if not isinstance(size,list) or len(size)!=2 or any(type(v) not in (float,int) or not 0<v<=100 for v in size):
        return finish(outdir,audit,"failed",["figsize must be a pair of positive inches up to 100"])
    fig_inches=tuple(size)
    if "width_mm" in spec or "height_mm" in spec:
        if not ("width_mm" in spec and "height_mm" in spec):
            fatal.append("spec.width_mm and spec.height_mm must be provided together")
        elif "figsize" in spec:
            fatal.append("spec.width_mm/height_mm cannot be combined with spec.figsize")
        else:
            page_dims = []
            for key in ("width_mm", "height_mm"):
                value = spec.get(key)
                if (isinstance(value, bool) or not isinstance(value, (int, float))
                        or not math.isfinite(float(value))):
                    fatal.append(f"spec.{key} must be a finite number of millimetres")
                elif not MIN_PAGE_MM <= float(value) <= MAX_PAGE_MM:
                    fatal.append(f"spec.{key} must be between {MIN_PAGE_MM:g} and {MAX_PAGE_MM:g} mm")
                else:
                    page_dims.append(float(value))
            if len(page_dims) == 2:
                fig_inches = (page_dims[0] / 25.4, page_dims[1] / 25.4)
                page_source = "width_mm/height_mm"
    if fatal:
        return finish(outdir, audit, "failed", fatal)
    if fig_inches[0]*fig_inches[1]*dpi*dpi > 60000000:
        return finish(outdir,audit,"failed",["PNG above 60 million pixels: choose a smaller target"])
    csv_spec = Path(csv_field)
    csv_path = csv_spec if csv_spec.is_absolute() else (spec_path.parent / csv_spec).resolve()
    if not csv_path.is_file():
        return finish(outdir, audit, "failed", [f"csv not found: {csv_path}"])
    audit["source"] = {"csv": str(csv_path), "name": csv_spec.name, "sha256": sha256_file(csv_path)}
    try:
        with csv_path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            rows, fieldnames = list(reader), reader.fieldnames or []
    except Exception as exc:
        return finish(outdir, audit, "failed", [f"cannot read csv: {exc}"])
    audit["source"].update({"rows_total": len(rows), "columns": fieldnames})
    if len(set(fieldnames))!=len(fieldnames): return finish(outdir,audit,"failed",["ambiguous CSV column names"])
    if not rows:
        return finish(outdir, audit, "failed", ["csv has no data rows"])
    if xcol not in fieldnames:
        return finish(outdir, audit, "failed", [f"x column not found: {xcol}"])
    clean = []
    for idx, item in enumerate(raw_series):
        ycol = item.get("y") if isinstance(item, dict) else None
        if not isinstance(ycol, str) or ycol not in fieldnames:
            audit["unresolved"].append({"series_index": idx, "reason": "unusable y column", "y": ycol}); continue
        errcol = item.get("error") if isinstance(item.get("error"), str) else None
        if errcol and errcol not in fieldnames:
            audit["unresolved"].append({"series_index": idx, "series": ycol, "reason": f"missing error column: {errcol}"}); continue
        etype = item.get("error_type") or ""
        if etype not in ERROR_TYPES:
            audit["warnings"].append(f"series {ycol}: unknown error_type '{etype}' treated as 'unknown'"); etype = "unknown"
        style = {}
        if isinstance(item, dict):
            if "color" in item:
                value = item.get("color")
                if not isinstance(value, str) or not HEX_COLOR.match(value.strip()):
                    fatal.append(f"spec.series[{idx}].color must be a #RRGGBB hex string")
                else:
                    style["color"] = value.strip()
            if "marker" in item:
                value = item.get("marker")
                if not isinstance(value, str) or value not in MARKERS:
                    fatal.append(f"spec.series[{idx}].marker must be one of {sorted(MARKERS)}")
                else:
                    style["marker"] = value
            if "linestyle" in item:
                value = item.get("linestyle")
                if not isinstance(value, str) or value not in LINESTYLES:
                    fatal.append(f"spec.series[{idx}].linestyle must be one of {sorted(LINESTYLES)}")
                else:
                    style["linestyle"] = value
        clean.append({"y": ycol, "label": str(item.get("label") or ycol), "error": errcol,
                      "error_type": etype, "style": style})
    if fatal:
        return finish(outdir, audit, "failed", fatal)
    if not clean:
        return finish(outdir, audit, "failed", ["no usable series after column validation"])
    if x_requested == "categorical":
        x_present = [row.get(xcol) for row in rows if not is_blank(row.get(xcol))]
    else:
        # Automatic/numeric inference ignores recognized missing/non-finite
        # tokens so numeric spacing is preserved instead of collapsing to
        # evenly-spaced categories.
        x_present = [row.get(xcol) for row in rows if x_missing_reason(row.get(xcol)) is None]
    if not x_present:
        return finish(outdir, audit, "failed", [f"x column has no usable values: {xcol}"])
    mixed_x = False
    if x_requested == "categorical":
        numeric_x = False
    elif x_requested == "numeric":
        numeric_x = True
    else:
        flags = [can_float(value) for value in x_present]
        numeric_x = any(flags)
        mixed_x = numeric_x and not all(flags)
    categories = [] if numeric_x else list(dict.fromkeys(str(v).strip() for v in x_present))
    positions = {} if numeric_x else {name: i for i, name in enumerate(categories)}
    audit["mapping"] = {
        "x": xcol, "x_type_requested": x_requested,
        "x_type": "numeric" if numeric_x else "categorical", "x_categories": categories,
        "xlabel": append_unit(spec.get("xlabel") or xcol, spec.get("xunit")),
        "ylabel": append_unit(spec.get("ylabel") or clean[0]["label"], spec.get("yunit")),
        "kind": kind, "yscale": yscale,
    }
    if mixed_x:
        audit["warnings"].append("automatic x mode found mixed numeric and non-numeric values; non-numeric rows are excluded")
        audit["unresolved"].append({
            "reason": "x_type_uncertain_mixed_values", "x": xcol,
            "examples": [str(v).strip() for v in x_present if not can_float(v)][:5],
            "guidance": "set spec.x_type to 'numeric' to keep numeric spacing and exclude non-numeric rows, "
                        "or to 'categorical' to treat every non-empty value as a literal label",
        })
    excl, omit = audit["exclusions"], audit["omissions"]
    series_data = []
    for item in clean:
        xs, ys, errs, mapped, label = [], [], [], [], item["label"]
        for row_no, row in enumerate(rows, start=1):
            rx = row.get(xcol)
            if x_requested != "categorical":
                reason = x_missing_reason(rx)
                if reason:
                    note(excl, row_no, label, xcol, reason, rx); continue
            elif is_blank(rx):
                note(excl, row_no, label, xcol, "missing_x", rx); continue
            if numeric_x:
                xv = number(rx)
                if xv is None:
                    note(excl, row_no, label, xcol, "nonfinite_x" if can_float(rx) else "nonnumeric_x", rx); continue
            else:
                key = str(rx).strip()
                if key not in positions:
                    note(excl, row_no, label, xcol, "unknown_category", rx); continue
                xv = float(positions[key])
            ry = row.get(item["y"])
            if is_blank(ry):
                note(excl, row_no, label, item["y"], "missing_y"); continue
            yv = number(ry)
            if yv is None:
                note(excl, row_no, label, item["y"], "nonfinite_y", ry); continue
            if yscale == "log" and yv <= 0:
                note(excl, row_no, label, item["y"], "nonpositive_y_for_log", ry); continue
            err, raw_err = None, row.get(item["error"]) if item["error"] else None
            if item["error"]:
                ev = number(raw_err)
                if is_blank(raw_err):
                    note(omit, row_no, label, item["error"], "missing_error")
                elif ev is None:
                    note(omit, row_no, label, item["error"], "nonfinite_error", raw_err)
                elif ev < 0:
                    note(omit, row_no, label, item["error"], "negative_error_magnitude", raw_err)
                elif yscale == "log" and yv - ev <= 0:
                    note(omit, row_no, label, item["error"], "error_crosses_zero_on_log", raw_err)
                else:
                    err = ev
            xs.append(xv); ys.append(yv); errs.append(err)
            mapped.append({"row": row_no, "x": xv, "y": yv, "error": err, "raw": {"x": rx, "y": ry, "error": raw_err}})
        series_data.append({"spec": item, "x": xs, "y": ys, "err": errs, "rows": mapped})
    audit["validation"] = {"yscale": yscale, "log_nonpositive_excluded": sum(1 for e in excl if e["reason"] == "nonpositive_y_for_log"),
                           "bar_zero_baseline": "zero" if kind == "bar" else "not_applicable"}
    if kind == "bar":
        audit["warnings"].append("Bar length encodes magnitude from zero; avoid bars for ratios or non-zero-baseline comparisons.")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.image as mpimg
        import matplotlib.pyplot as plt
        from matplotlib import font_manager
    except Exception as exc:
        return finish(outdir, audit, "failed", [f"matplotlib unavailable: {exc}"])
    base_sans = ["DejaVu Sans", "Noto Sans CJK SC", "Microsoft YaHei", "SimHei", "Arial"]
    installed = {}
    for entry in font_manager.fontManager.ttflist:
        installed.setdefault(entry.name.lower(), entry.name)
    requested_family = font_family.strip() if isinstance(font_family, str) else None
    fallback_used = False
    if requested_family:
        resolved_family = installed.get(requested_family.lower())
        if resolved_family:
            sans_serif = [resolved_family] + [name for name in base_sans if name.lower() != resolved_family.lower()]
        else:
            resolved_family = next((name for name in base_sans if name.lower() in installed), base_sans[0])
            sans_serif = list(base_sans)
            fallback_used = True
            audit["warnings"].append(
                f"requested font family '{requested_family}' is not installed; using fallback '{resolved_family}'")
    else:
        resolved_family = next((name for name in base_sans if name.lower() in installed), base_sans[0])
        sans_serif = list(base_sans)
    rc = {
        "font.family": "sans-serif",
        "font.sans-serif": sans_serif,
        "savefig.bbox": None,
        "svg.fonttype": "none", "pdf.fonttype": 42, "ps.fonttype": 42, "axes.unicode_minus": False,
    }
    if font_size_pt is not None:
        rc["font.size"] = float(font_size_pt)
    plt.rcParams.update(rc)
    try:
        fig, ax = plt.subplots(figsize=fig_inches)
    except Exception as exc:
        return finish(outdir, audit, "failed", [f"cannot create figure: {exc}"])
    target_w_in, target_h_in = (float(value) for value in fig.get_size_inches())
    audit["layout"] = {
        "size_source": page_source,
        "target": {
            "width_in": round(target_w_in, 6), "height_in": round(target_h_in, 6),
            "width_mm": round(target_w_in * 25.4, 3), "height_mm": round(target_h_in * 25.4, 3),
        },
        "actual": {},
        "bbox_inches": None,
        "exact_size_expected": True,
    }
    reports = []
    ticks=sorted(set(x for data in series_data for x in data["x"]))
    step=min((b-a for a,b in zip(ticks,ticks[1:])),default=1)
    bar_width=step*float(spec.get("bar_width",0.8))/len(series_data)
    if kind=="bar":audit["mapping"]["bar_width"]=bar_width
    for si, data in enumerate(series_data):
        item, label = data["spec"], data["spec"]["label"]
        style_spec = item.get("style", {})
        color = style_spec.get("color", PALETTE[si % len(PALETTE)])
        color_source = "spec.series.color" if "color" in style_spec else "palette"
        marker = style_spec.get("marker", "o")
        marker_source = "spec.series.marker" if "marker" in style_spec else "default"
        linestyle = style_spec.get("linestyle", "-")
        linestyle_source = "spec.series.linestyle" if "linestyle" in style_spec else "default"
        if kind == "bar":
            if "marker" in style_spec:
                audit["warnings"].append(f"series {item['label']}: marker is not applicable to bar charts and was ignored")
            if "linestyle" in style_spec:
                audit["warnings"].append(f"series {item['label']}: linestyle is not applicable to bar charts and was ignored")
        elif kind == "scatter" and "linestyle" in style_spec:
            audit["warnings"].append(f"series {item['label']}: linestyle is not applicable to scatter series and was ignored")
        xs, ys, gids = data["x"], data["y"], []
        if item.get("error"):
            if item.get("error_type") in ("unknown",""):
                audit["unresolved"].append({"series":label,"reason":"unknown supplied error meaning"})
            label+=" ("+(item.get("error_type") or "unspecified error").upper()+")"
        if kind=="bar":
            xs=[x+(si-(len(series_data)-1)/2)*bar_width for x in xs]
            for row,xp in zip(data["rows"],xs):row["draw_x"]=xp
        if ys:
            if kind == "scatter":
                artist = ax.scatter(xs, ys, s=28, color=color, marker=marker, edgecolors="white", linewidths=0.5, label=label, zorder=3)
                artist.set_gid(f"series-{si}"); gids.append(f"series-{si}")
            elif kind == "bar":
                bars = ax.bar(xs, ys, width=bar_width, color=color, edgecolor="white", linewidth=0.5, label=label, zorder=2)
                for bi, patch in enumerate(bars.patches):
                    gid = f"series-{si}-bar-{bi}"; patch.set_gid(gid); gids.append(gid)
            else:
                line_x,line_y=[],[]
                for j,row in enumerate(data["rows"]):
                    if j and row["row"]!=data["rows"][j-1]["row"]+1:
                        line_x.append(math.nan)
                        line_y.append(math.nan)
                    line_x.append(xs[j])
                    line_y.append(ys[j])
                artist, = ax.plot(line_x, line_y, marker=marker, linestyle=linestyle, markersize=4,
                                  linewidth=1.6, color=color, label=label, zorder=3)
                artist.set_gid(f"series-{si}"); gids.append(f"series-{si}")
            pairs = [(x, y, e) for x, y, e in zip(xs, ys, data["err"]) if e is not None]
            if pairs:
                try:
                    container = ax.errorbar([p[0] for p in pairs], [p[1] for p in pairs], yerr=[p[2] for p in pairs],
                                            fmt="none", ecolor=color, capsize=3, elinewidth=1.0, capthick=1.0, zorder=2)
                    for ai, art in enumerate(container.lines[1] + container.lines[2]):
                        try:
                            art.set_gid(f"series-{si}-error-{ai}"); gids.append(f"series-{si}-error-{ai}")
                        except Exception:
                            pass
                except Exception as exc:
                    audit["unresolved"].append(f"series {label}: error bars not drawn: {exc}")
        else:
            audit["unresolved"].append({"series": label, "reason": "no valid rows after exclusions"})
        applied_marker = marker if kind in ("line", "scatter") else None
        applied_linestyle = linestyle if kind == "line" else None
        reports.append({"index": si, "y": item["y"], "label": label, "error": item["error"],
                        "error_type": item["error_type"], "n_points": len(ys), "gids": gids,
                        "style": {
                            "color": color,
                            "marker": applied_marker,
                            "linestyle": applied_linestyle,
                            "color_source": color_source,
                            "marker_source": marker_source if applied_marker else "not_applicable",
                            "linestyle_source": linestyle_source if applied_linestyle else "not_applicable",
                            "requested": dict(style_spec),
                        },
                        "rows": data["rows"]})
    if not numeric_x:
        ax.set_xticks(range(len(categories)))
        rotate = 30 if any(len(name) > 8 for name in categories) else 0
        ax.set_xticklabels(categories, rotation=rotate, ha="right" if rotate else "center")
    ax.set_xlabel(audit["mapping"]["xlabel"]); ax.set_ylabel(audit["mapping"]["ylabel"])
    if spec.get("title"):
        ax.set_title(str(spec["title"]))
    ax.set_yscale(yscale)
    ax.grid(axis="y", color="#d9d9d9", linewidth=0.6, alpha=0.8); ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    show_legend = (legend_setting if isinstance(legend_setting, bool)
                   else (len(series_data) > 1 or any(i["spec"]["error"] for i in series_data)))
    audit["layout"]["legend"] = show_legend
    if show_legend:
        ax.legend(frameon=False, loc="best")
    fig.tight_layout()
    outputs = {}
    try:
        for fmt in ("svg", "pdf", "png"):
            path = outdir / f"chart.{fmt}"
            kwargs = {"format": fmt, "facecolor": "white", "bbox_inches": None}
            if fmt == "png":
                kwargs["dpi"] = dpi
            fig.savefig(path, **kwargs)
            outputs[fmt] = {"path": path.name, "bytes": path.stat().st_size, "sha256": sha256_file(path)}
    except Exception as exc:
        plt.close(fig)
        return finish(outdir, audit, "failed", [f"cannot save outputs: {exc}"])
    plt.close(fig)
    audit["outputs"] = outputs
    svg_text = (outdir / "chart.svg").read_text(encoding="utf-8")
    svg_w_in = svg_h_in = None
    svg_tag = re.search(r"<svg\b[^>]*>", svg_text)
    if svg_tag:
        width_match = re.search(r'\bwidth="([0-9.]+)pt"', svg_tag.group(0))
        height_match = re.search(r'\bheight="([0-9.]+)pt"', svg_tag.group(0))
        if width_match and height_match:
            svg_w_in = float(width_match.group(1)) / 72.0
            svg_h_in = float(height_match.group(1)) / 72.0
    if svg_w_in is not None and svg_h_in is not None:
        audit["layout"]["actual"] = {
            "width_in": round(svg_w_in, 6), "height_in": round(svg_h_in, 6),
            "width_mm": round(svg_w_in * 25.4, 3), "height_mm": round(svg_h_in * 25.4, 3),
            "method": "svg_physical_size",
        }
        layout_ok = abs(svg_w_in - target_w_in) <= 0.02 and abs(svg_h_in - target_h_in) <= 0.02
    else:
        audit["layout"]["actual"] = {
            "width_in": round(target_w_in, 6), "height_in": round(target_h_in, 6),
            "width_mm": round(target_w_in * 25.4, 3), "height_mm": round(target_h_in * 25.4, 3),
            "method": "figure_size",
        }
        layout_ok = True
    found = set(re.findall(r'\bid="([^"]+)"', svg_text))
    for report in reports:
        report["gids_found"] = [gid for gid in report["gids"] if gid in found]
        report["gid_mapping_ok"] = len(report["gids_found"]) == len(report["gids"])
        if not report["gid_mapping_ok"]:
            audit["unresolved"].append({"series": report["label"], "reason": "svg_gid_not_found",
                                        "expected": report["gids"], "found": report["gids_found"]})
    audit["series"] = reports
    try:
        ET.fromstring(svg_text); svg_ok = "<svg" in svg_text
    except ET.ParseError:
        svg_ok = False
    pdf_bytes = (outdir / "chart.pdf").read_bytes()
    pdf_ok = pdf_bytes.startswith(b"%PDF-") and b"%%EOF" in pdf_bytes[-1024:]
    png_bytes = (outdir / "chart.png").read_bytes()
    png_ok, png_shape = png_bytes.startswith(b"\x89PNG\r\n\x1a\n"), None
    if png_ok:
        try:
            png_shape = list(mpimg.imread(outdir / "chart.png").shape)
        except Exception:
            png_ok = False
    if png_shape:
        audit["layout"]["actual"].update({
            "width_px": png_shape[1], "height_px": png_shape[0], "dpi": dpi,
        })
    gids_ok = all(report["gid_mapping_ok"] for report in reports)
    checks = {
        "svg_reopen": {"ok": svg_ok, "text_elements": svg_text.count("<text")},
        "svg_text_editable": {"ok": "<text" in svg_text, "svg_fonttype": plt.rcParams["svg.fonttype"]},
        "pdf_reopen": {"ok": pdf_ok, "signature": pdf_bytes[:5].decode("latin-1")},
        "png_reopen": {"ok": png_ok, "shape": png_shape},
        "gid_mapping": {"ok": gids_ok, "series_mapped": sum(1 for r in reports if r["gid_mapping_ok"]), "series_total": len(reports)},
        "figure_size": {"ok": layout_ok, "bbox_inches": None,
                        "target": audit["layout"]["target"], "actual": audit["layout"]["actual"]},
    }
    audit["checks"] = checks
    audit["fonts"] = {
        "sans_serif": list(plt.rcParams["font.sans-serif"]),
        "pdf_fonttype": plt.rcParams["pdf.fonttype"],
        "requested_family": requested_family,
        "actual_family": resolved_family,
        "fallback": fallback_used,
        "font_size_pt": float(plt.rcParams["font.size"]),
    }
    audit["limitations"] = ["Error bars use supplied magnitudes only.", "error_type does not rescale values.",
                            "Categorical x follows row order.", "x_type auto/numeric excludes missing/non-finite x tokens; categorical keeps literal labels.",
                            "Series color/marker/linestyle alter appearance only; observations, units, gaps and error values are never changed to fit layout.",
                            "Requested fonts are used only when installed; otherwise the recorded fallback is used.",
                            "width_mm/height_mm set the exact physical figure size; outputs are saved without bbox_inches='tight'.",
                            "Audit records output facts, not domain correctness."]
    core_ok = all(checks[n]["ok"] for n in ("svg_reopen", "svg_text_editable", "pdf_reopen", "png_reopen", "figure_size"))
    gaps = bool(excl or omit or audit["unresolved"])
    audit["status"] = "failed" if not core_ok else ("partial" if gaps or not gids_ok else "ok")
    write_audit(outdir, audit)
    print(f"{audit['status'].upper()}: wrote chart.svg, chart.pdf, chart.png, chart-audit.json to {outdir}")
    if gaps:
        print(f"gaps: {len(excl)} exclusions, {len(omit)} omissions, {len(audit['unresolved'])} unresolved")
    return 0 if audit["status"] != "failed" else 1

if __name__ == "__main__":
    raise SystemExit(main())
