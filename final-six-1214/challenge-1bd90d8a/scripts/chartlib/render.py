"""Matplotlib renderer: source-resolved values -> editable, bound figure."""

import json
import math
import os
import struct
from xml.sax.saxutils import escape

from .errors import ChartError
from .source import resolve_comparisons, resolve_series
from .spec import SYMBOL_MARKERS, effective_style, validate_spec
from .util import ensure_dir, label_text, sha256_file
from .verify import artifact_record

SKILL_VERSION = "1.0.0"


def _channel_value(record):
    return record["value"]


def _log_check(scale, values, axis):
    if scale != "log":
        return
    for value in values:
        if not isinstance(value, (int, float)):
            raise ChartError(
                "AXES_INVALID",
                f"axes.{axis} is log but the channel is categorical; use a "
                "numeric channel.",
            )
        if value <= 0:
            raise ChartError(
                "LOG_NONPOSITIVE",
                f"axes.{axis} is log but a plotted value is {value!r} (must be > 0).",
                {"axis": axis, "value": value},
            )


def _log_error_interval_check(scale, observations, errors, axis, series_id):
    """Reject a log-axis error interval whose endpoint is non-positive.

    Errors are explicit, symmetric magnitudes, so the observed interval is
    ``observation ± error``. Matplotlib silently drops (clips) a non-positive
    log endpoint, leaving an interval that still looks plausible. This check
    fails closed before any figure exists; it never converts, clips or infers
    an uncertainty.
    """
    if scale != "log" or errors is None:
        return
    for observation, error in zip(observations, errors):
        center = observation["value"]
        magnitude = error["value"]
        lower = center - magnitude
        upper = center + magnitude
        if lower <= 0 or upper <= 0:
            raise ChartError(
                "LOG_ERROR_INTERVAL_NONPOSITIVE",
                f"axes.{axis} is log but series {series_id!r} observation "
                f"{center!r} ± {magnitude!r} at physical row "
                f"{observation['row']} spans a non-positive endpoint "
                f"({lower!r} to {upper!r}); a log error interval must stay "
                "positive. Supply a source-verified positive interval or use a "
                "linear axis; uncertainty is never clipped or converted.",
                {
                    "axis": axis,
                    "series": series_id,
                    "row": observation["row"],
                    "observation": center,
                    "error": magnitude,
                    "lower": lower,
                    "upper": upper,
                },
            )


def validate_log_axes(spec, resolved):
    """Central-value and error-interval checks for every logarithmic axis.

    Runs before any figure exists so a non-positive log endpoint can never be
    silently clipped by Matplotlib. Central values are checked for all resolved
    series (preserving ``LOG_NONPOSITIVE``); error intervals are checked for
    actually plotted (visible) series only. No value is converted or inferred.
    """
    axes = spec.get("axes") or {}
    x_axis = axes.get("x") or {}
    y_axis = axes.get("y") or {}

    if spec.get("chart",{}).get("type")=="bar":
        if y_axis.get("scale")=="log":
            raise ChartError("BAR_BASELINE","A zero-origin bar has no logarithmic baseline. Use a sourced dot plot or an authorized linear axis.")
        if (y_axis.get("min") is not None and float(y_axis["min"])>0) or (y_axis.get("max") is not None and float(y_axis["max"])<0):
            raise ChartError("BAR_BASELINE","Explicit limits clip the zero baseline. Use a point chart or include zero.")
    if x_axis.get("scale") == "log":
        for entry in resolved:
            if entry["spec"]["x"].get("type", "number") == "category":
                raise ChartError(
                    "AXES_INVALID",
                    "axes.x cannot be log for a categorical x channel.",
                )
    x_numeric = []
    for entry in resolved:
        if entry["spec"]["x"].get("type", "number") == "number":
            x_numeric.extend(record["value"] for record in entry["x"])
    y_numeric = [record["value"] for entry in resolved for record in entry["y"]]
    _log_check(x_axis.get("scale", "linear"), x_numeric, "x")
    _log_check(y_axis.get("scale", "linear"), y_numeric, "y")

    x_scale = x_axis.get("scale", "linear")
    y_scale = y_axis.get("scale", "linear")
    for entry in resolved:
        if entry["spec"].get("visible", True) is False:
            continue
        series_id = entry["spec"]["id"]
        _log_error_interval_check(
            x_scale, entry["x"], entry["xerr"], "x", series_id)
        _log_error_interval_check(
            y_scale, entry["y"], entry["yerr"], "y", series_id)


def _to_value_space(value, y_scale):
    """Map a y value to a linear vertical coordinate (log10 for log axes)."""
    if y_scale == "log":
        return math.log10(value)
    return value


def _from_value_space(value, y_scale):
    """Map a linear vertical coordinate back to a y data value."""
    if y_scale == "log":
        return 10.0 ** value
    return value


def _spans_overlap(left_a, right_a, left_b, right_b):
    return left_a <= right_b and left_b <= right_a


def _plan_comparison_placements(comparisons, plot_x, plot_y, plot_yerr,
                                plot_xerr, y_scale, axis_span_v,
                                data_span_v):
    """Assign each bracket a level that clears intervening data and peers.

    ``v`` is a linear vertical coordinate: the data value on a linear axis and
    ``log10(value)`` on a log axis.  A bracket's base level sits above every
    plotted observation whose horizontal extent (including x error) overlaps
    the bracket span, so an intervening taller point plus its vertical error is
    never crossed.  Brackets with overlapping spans are pushed onto distinct
    levels; disjoint spans may share a level.  Only resolved plotted values are
    inspected; nothing is inferred.
    """
    if not comparisons:
        return []
    if not math.isfinite(axis_span_v) or axis_span_v <= 0:
        axis_span_v = 1.0
    if not math.isfinite(data_span_v) or data_span_v <= 0:
        data_span_v = axis_span_v

    items = []
    for order, comp in enumerate(comparisons):
        left = comp["left"]
        right = comp["right"]
        lx = plot_x[left["series"]][left["point_index"]]
        rx = plot_x[right["series"]][right["point_index"]]
        lo, hi = (lx, rx) if lx <= rx else (rx, lx)

        max_top = None
        for sid, xs in plot_x.items():
            ys = plot_y.get(sid)
            if ys is None:
                continue
            yerrs = (plot_yerr or {}).get(sid)
            xerrs = (plot_xerr or {}).get(sid)
            for index, px in enumerate(xs):
                horizontal = float(xerrs[index]) if xerrs else 0.0
                if px + horizontal < lo or px - horizontal > hi:
                    continue
                top = float(ys[index])
                if yerrs:
                    top += float(yerrs[index])
                if max_top is None or top > max_top:
                    max_top = top
        if max_top is None:
            max_top = max(
                float(plot_y[left["series"]][left["point_index"]]),
                float(plot_y[right["series"]][right["point_index"]]),
            )
        clear_v = _to_value_space(max_top, y_scale)

        offset = comp.get("y_offset")
        if y_scale == "log":
            factor = 1.0 + (offset if offset is not None else 0.08)
            if factor <= 1.0:
                factor = 1.08
            gap_v = math.log10(factor)
        else:
            gap_v = (offset if offset is not None else 0.06) * data_span_v
        # Keep every bracket and its label readable on a tight/fixed axis.
        min_gap_v = 0.04 * axis_span_v
        if gap_v < min_gap_v:
            gap_v = min_gap_v
        if not math.isfinite(gap_v) or gap_v <= 0:
            gap_v = 0.01 * axis_span_v

        items.append({
            "comp": comp,
            "order": order,
            "lx": lx,
            "rx": rx,
            "lo": lo,
            "hi": hi,
            "gap_v": gap_v,
            "v_min": clear_v + gap_v,
        })

    max_gap_v = max(item["gap_v"] for item in items)
    step_v = max_gap_v * 1.5
    min_step_v = 0.045 * axis_span_v
    if step_v < min_step_v:
        step_v = min_step_v
    if not math.isfinite(step_v) or step_v <= 0:
        step_v = max_gap_v if max_gap_v > 0 else 1.0

    # Highest clearance first gives deterministic, tight packing.  A later,
    # lower bracket only moves up when an overlapping span already occupies a
    # level that is too close vertically.
    ordered = sorted(items, key=lambda item: (
        -item["v_min"], str(item["comp"]["id"]), item["order"]))
    placed = []
    for item in ordered:
        v = item["v_min"]
        while True:
            conflicts = [
                previous for previous in placed
                if _spans_overlap(previous["lo"], previous["hi"],
                                  item["lo"], item["hi"])
                and abs(v - previous["v"]) < step_v - 1e-12
            ]
            if not conflicts:
                break
            v = max(previous["v"] for previous in conflicts) + step_v
        item["v"] = v
        item["label_v"] = v + item["gap_v"] * 0.35
        placed.append(item)

    return [dict(item) for item in sorted(items, key=lambda item: item["order"])]


def _apply_category_ticklabels(ax, categories, rotation):
    rotation = float(rotation)
    if rotation == 0 or abs(rotation) >= 90:
        horizontal, vertical = "center", "top"
    else:
        horizontal, vertical = "right", "top"
    ax.set_xticks(range(len(categories)))
    ax.set_xticklabels(
        categories, rotation=rotation, ha=horizontal, va=vertical,
        rotation_mode="anchor",
    )


def _category_ticks_fit(fig, ax, padding=2.0):
    """Return True when measured category labels do not collide or run off."""
    try:
        renderer = fig.canvas.get_renderer()
        figure_box = fig.bbox
    except Exception:
        return True
    boxes = []
    for label in ax.get_xticklabels():
        if not str(label.get_text()).strip():
            continue
        try:
            box = label.get_window_extent(renderer)
        except Exception:
            return True
        boxes.append(box)
    if not boxes:
        return True
    boxes.sort(key=lambda box: box.x0)
    for box in boxes:
        if box.x0 < figure_box.x0 - 1.0 or box.x1 > figure_box.x1 + 1.0:
            return False
    for left, right in zip(boxes, boxes[1:]):
        if left.x1 + padding > right.x0:
            return False
    return True


def _fit_category_ticks(fig, ax, categories, style, x_axis):
    """Choose the smallest measured rotation whose labels no longer collide."""
    explicit = style.get("xtick_rotation")
    if explicit is None:
        explicit = x_axis.get("tick_rotation")
    if explicit is not None:
        try:
            rotation = float(explicit)
        except (TypeError, ValueError):
            rotation = 0.0
        _apply_category_ticklabels(ax, categories, rotation)
        return rotation

    for rotation in (0, 30, 45, 60, 90):
        _apply_category_ticklabels(ax, categories, rotation)
        try:
            fig.canvas.draw()
        except Exception:
            continue
        if _category_ticks_fit(fig, ax):
            return float(rotation)
    _apply_category_ticklabels(ax, categories, 90)
    return 90.0


def _build_bindings(resolved):
    bindings = []
    series_summary = []
    for entry in resolved:
        item = entry["spec"]
        sid = item["id"]
        count = len(entry["y"])
        series_summary.append({
            "id": sid,
            "name": item.get("name"),
            "symbol": item.get("symbol"),
            "n_points": count,
            "x_field": item["x"]["field"],
            "y_field": item["y"]["field"],
            "yerr_field": (item.get("yerr") or {}).get("field"),
            "xerr_field": (item.get("xerr") or {}).get("field"),
        })
        for index in range(count):
            record = {
                "gid": f"{sid}_p{index}",
                "series": sid,
                "series_name": item.get("name"),
                "point_index": index,
                "x": {
                    "field": item["x"]["field"],
                    "type": item["x"].get("type", "number"),
                    "unit": item["x"].get("unit"),
                    "row": entry["x"][index]["row"],
                    "key": entry["x"][index]["key"],
                    "raw": entry["x"][index]["raw"],
                    "value": _channel_value(entry["x"][index]),
                },
                "y": {
                    "field": item["y"]["field"],
                    "type": item["y"].get("type", "number"),
                    "unit": item["y"].get("unit"),
                    "row": entry["y"][index]["row"],
                    "key": entry["y"][index]["key"],
                    "raw": entry["y"][index]["raw"],
                    "value": _channel_value(entry["y"][index]),
                },
            }
            if entry["yerr"] is not None:
                record["yerr"] = {
                    "field": item["yerr"]["field"],
                    "unit": item["yerr"].get("unit"),
                    "row": entry["yerr"][index]["row"],
                    "raw": entry["yerr"][index]["raw"],
                    "value": _channel_value(entry["yerr"][index]),
                }
            if entry["xerr"] is not None:
                record["xerr"] = {
                    "field": item["xerr"]["field"],
                    "unit": item["xerr"].get("unit"),
                    "row": entry["xerr"][index]["row"],
                    "raw": entry["xerr"][index]["raw"],
                    "value": _channel_value(entry["xerr"][index]),
                }
            bindings.append(record)
    return bindings, series_summary


def _inject_svg_metadata(path, metadata):
    with open(path, "r", encoding="utf-8") as handle:
        content = handle.read()
    anchor = content.find("<svg")
    if anchor < 0:
        raise ChartError("EXPORT_CHECK_FAILED", "SVG has no <svg> root element.")
    end = content.find(">", anchor)
    payload = escape(json.dumps(metadata, ensure_ascii=False, sort_keys=True,
                                separators=(",", ":")))
    block = f'\n<metadata id="source-value-binding">{payload}</metadata>'
    content = content[:end + 1] + block + content[end + 1:]
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(content)


def _png_size(path):
    with open(path, "rb") as handle:
        header = handle.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
        return None, None
    width, height = struct.unpack(">II", header[16:24])
    return width, height


def _export_checks(paths, title, annotation_labels=None):
    checks = []
    labels = list(annotation_labels or [])
    for fmt, path in paths.items():
        record = artifact_record(path, fmt)
        if fmt == "svg":
            with open(path, "r", encoding="utf-8") as handle:
                content = handle.read()
            record["native_text_present"] = "<text" in content
            record["binding_metadata_present"] = (
                'id="source-value-binding"' in content
            )
            record["title_text_present"] = (
                title in content or escape(title) in content
            )
            record["annotation_count"] = len(labels)
            if labels:
                record["annotation_text_present"] = all(
                    text in content or escape(text) in content for text in labels
                )
        elif fmt == "png":
            width, height = _png_size(path)
            record["pixel_width"] = width
            record["pixel_height"] = height
            record["valid_png_header"] = width is not None
        elif fmt == "pdf":
            with open(path, "rb") as handle:
                head = handle.read(5)
            record["valid_pdf_header"] = head == b"%PDF-"
        checks.append(record)
    return checks


def render_chart(spec, base_dir=None, out_dir=".", formats=None,
                 filename="figure"):
    """Validate, resolve, draw and export. Returns a structured manifest."""
    validate_spec(spec)
    style = effective_style(spec)
    chosen = list(formats or style["formats"])
    for fmt in chosen:
        if fmt not in {"svg", "png", "pdf"}:
            raise ChartError("STYLE_INVALID", f"Unsupported format {fmt!r}.")
    table, resolved = resolve_series(spec, base_dir)
    if not resolved:
        raise ChartError("SERIES_INVALID", "No series to plot.")
    comparisons = resolve_comparisons(spec, table, resolved)

    axes = spec.get("axes") or {}
    x_axis = axes.get("x") or {}
    y_axis = axes.get("y") or {}
    chart_type = "line" if spec["chart"]["type"] == "errorbar" \
        else spec["chart"]["type"]

    # Log-scale checks (central values and observed error intervals) happen
    # before any figure is created.
    validate_log_axes(spec, resolved)

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.lines import Line2D
    except Exception as exc:
        raise ChartError("MATPLOTLIB_MISSING",
                         "matplotlib is required to render figures.",
                         {"error": f"{type(exc).__name__}: {exc}"})

    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": style["font_family"],
        "font.size": style["font_size"],
        "axes.linewidth": 0.8,
        "axes.unicode_minus": False,
        "svg.fonttype": "none",
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })

    warnings = []
    fig, ax = plt.subplots(
        figsize=(style["figure_width_in"], style["figure_height_in"]),
        dpi=style["dpi"],
    )
    fig.patch.set_facecolor(style["background"])
    ax.set_facecolor(style["background"])

    categories = []
    category_index = {}

    def x_positions(entry):
        channel = entry["spec"]["x"]
        if channel.get("type", "number") == "category":
            values = []
            for record in entry["x"]:
                token = str(record["value"])
                if token not in category_index:
                    category_index[token] = len(categories)
                    categories.append(token)
                values.append(category_index[token])
            return values
        return [record["value"] for record in entry["x"]]

    visible = [entry for entry in resolved
               if entry["spec"].get("visible", True) is not False]
    if not visible:
        raise ChartError("SERIES_INVALID", "All series are hidden; nothing to plot.")

    # Actual plotted data coordinates per series, used to anchor annotations.
    plot_x = {}
    plot_y = {}
    plot_yerr = {}
    plot_xerr = {}

    group_count = len(visible)
    for rank, entry in enumerate(visible):
        item = entry["spec"]
        sid = item["id"]
        color = item.get("color") or "#1f77b4"
        symbol = item.get("symbol", "circle")
        marker = item.get("marker") or SYMBOL_MARKERS[symbol]
        linestyle = item.get("linestyle", "-")
        linewidth = float(item.get("linewidth", style["line_width"]))
        marker_size = float(item.get("marker_size", style["marker_size"]))
        zorder = float(item.get("zorder", 3))
        xs = x_positions(entry)
        ys = [record["value"] for record in entry["y"]]
        yerrs = [record["value"] for record in entry["yerr"]] \
            if entry["yerr"] is not None else None
        xerrs = [record["value"] for record in entry["xerr"]] \
            if entry["xerr"] is not None else None

        if chart_type == "bar":
            width = float(style["bar_width"]) / group_count
            offset = (rank - (group_count - 1) / 2.0) * width
            positions = [position + offset for position in xs]
            bar_plot_x = positions
            bars = ax.bar(
                positions, ys, width=width * 0.92, color=color,
                edgecolor="#222222", linewidth=0.5,
                yerr=yerrs, xerr=xerrs,
                capsize=3 if yerrs is not None or xerrs is not None else 0,
                zorder=zorder, label=None,
            )
            for index, bar in enumerate(bars):
                bar.set_gid(f"{sid}_p{index}")
            if item.get("symbol") or item.get("marker"):
                # A symbol declared in the legend belongs on its actual observation.
                glyphs = ax.scatter(positions, ys, marker=marker, color=color,
                                    edgecolors="white", linewidths=.6, s=marker_size**2,
                                    zorder=zorder+1)
                glyphs.set_gid(sid+"_bar_symbols")
            plot_x[sid] = bar_plot_x
        else:
            if chart_type in {"line"} and linestyle not in ("", "None", "none", None):
                line, = ax.plot(
                    xs, ys, color=color, linestyle=linestyle,
                    linewidth=linewidth, marker="", zorder=zorder - 1,
                )
                line.set_gid(f"{sid}_line")
            if yerrs is not None or xerrs is not None:
                ax.errorbar(
                    xs, ys, yerr=yerrs, xerr=xerrs, fmt="none",
                    ecolor=color, elinewidth=max(0.6, linewidth * 0.7),
                    capsize=3, zorder=zorder - 1,
                )
            for index, (px, py) in enumerate(zip(xs, ys)):
                point = ax.scatter(
                    [px], [py], s=marker_size * marker_size * 2.0,
                    marker=marker, color=color, edgecolors=color,
                    linewidths=0.4, zorder=zorder,
                )
                point.set_gid(f"{sid}_p{index}")
            plot_x[sid] = xs
        plot_y[sid] = ys
        plot_yerr[sid] = yerrs
        plot_xerr[sid] = xerrs

    # Legend: either the declared one-to-one mapping or an explicit auto note.
    legend_cfg = spec.get("legend") or {}
    legend_handles = []
    legend_labels = []
    if legend_cfg.get("show", True):
        entries = legend_cfg.get("entries")
        if entries is None:
            entries = [
                {"series": entry["spec"]["id"],
                 "label": entry["spec"].get("name"),
                 "symbol": entry["spec"].get("symbol")}
                for entry in visible
            ]
            warnings.append(
                "Legend entries were not declared; generated from series names. "
                "Declare legend.entries for a reviewable one-to-one key."
            )
        for entry in entries:
            sid = entry["series"]
            if sid not in {item["spec"]["id"] for item in visible}:
                continue
            item = next(x["spec"] for x in visible if x["spec"]["id"] == sid)
            symbol = item.get("symbol", "circle")
            declared = entry.get("symbol")
            if declared is not None and declared != symbol:
                raise ChartError(
                    "LEGEND_SERIES_MISMATCH",
                    f"Legend symbol for {sid!r} contradicts the series symbol.",
                    {"series": sid, "legend": declared, "series_symbol": symbol},
                )
            marker = item.get("marker") or SYMBOL_MARKERS[symbol]
            ls = item.get("linestyle", "-") if chart_type == "line" else "None"
            if ls in ("", "None", "none", None):
                ls = "None"
            if chart_type == "bar" and not (item.get("symbol") or item.get("marker")):
                from matplotlib.patches import Patch
                legend_handles.append(Patch(facecolor=item.get("color") or "#1f77b4",edgecolor="#222222"))
                legend_labels.append(str(entry.get("label") or item.get("name")))
                continue
            legend_handles.append(Line2D(
                [0], [0], color=item.get("color") or "#1f77b4", marker=marker,
                linestyle=ls,
                linewidth=float(item.get("linewidth", style["line_width"])),
                markersize=float(item.get("marker_size", style["marker_size"])),
            ))
            legend_labels.append(str(entry.get("label") or item.get("name")))
        if legend_handles:
            position = legend_cfg.get("position") or style["legend_position"]
            if position not in {
                "best", "upper right", "upper left", "lower right", "lower left",
                "right", "center left", "center right", "lower center",
                "upper center", "center",
            }:
                warnings.append(f"Unknown legend position {position!r}; using 'best'.")
                position = "best"
            frame = legend_cfg.get("frame", style["legend_frame"])
            ax.legend(legend_handles, legend_labels, loc=position,
                      frameon=bool(frame),
                      fontsize=max(1.0, style["font_size"] - 1))

    # Axis labels carry units and log scale explicitly.
    xlabel = label_text(x_axis.get("label"))
    ylabel = label_text(y_axis.get("label"))
    if x_axis.get("scale") == "log":
        xlabel = (xlabel + " [log]").strip()
    if y_axis.get("scale") == "log":
        ylabel = (ylabel + " [log]").strip()
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    if x_axis.get("scale") in {"linear", "log"}:
        ax.set_xscale(x_axis["scale"])
    if y_axis.get("scale") in {"linear", "log"}:
        ax.set_yscale(y_axis["scale"])
    if x_axis.get("min") is not None or x_axis.get("max") is not None:
        ax.set_xlim(left=x_axis.get("min"), right=x_axis.get("max"))
    if y_axis.get("min") is not None or y_axis.get("max") is not None:
        ax.set_ylim(bottom=y_axis.get("min"), top=y_axis.get("max"))

    if categories:
        _fit_category_ticks(fig, ax, categories, style, x_axis)

    # Source-bound comparison annotations: an editable bracket plus the literal
    # source label, anchored to the actual plotted points (bar offsets included).
    annotation_artists = []

    def _resolve_annotation_collisions():
        """Nudge annotations clear of the legend/title without moving data."""
        if not annotation_artists:
            return
        y_max_declared = y_axis.get("max")
        for _attempt in range(30):
            try:
                fig.canvas.draw()
                renderer = fig.canvas.get_renderer()
            except Exception:
                return
            obstacles = []
            legend = ax.get_legend()
            if legend is not None:
                try:
                    obstacles.append(
                        ("legend", legend.get_window_extent(renderer)))
                except Exception:
                    pass
            title_artist = ax.title
            if title_artist is not None and title_artist.get_text().strip():
                try:
                    obstacles.append(
                        ("title", title_artist.get_window_extent(renderer)))
                except Exception:
                    pass
            hit = None
            for artist in annotation_artists:
                try:
                    box = artist.get_window_extent(renderer)
                except Exception:
                    continue
                if box.y1 + fig.dpi * 3/72 > ax.bbox.y1:
                    hit = "plot top"
                    break
                for name, obstacle in obstacles:
                    if (box.x0 < obstacle.x1 and obstacle.x0 < box.x1
                            and box.y0 < obstacle.y1
                            and obstacle.y0 < box.y1):
                        hit = name
                        break
                if hit:
                    break
            if hit is None:
                return
            if y_max_declared is not None:
                plt.close(fig)
                raise ChartError(
                    "COMPARISON_AXIS_BOUNDS",
                    "The source-bound comparison collides with the legend or "
                    "title and does not fit within the explicit y maximum. "
                    "Review the authorized axis bounds or omit the annotation.",
                    {"y_max": y_max_declared, "obstacle": hit},
                )
            bottom, top = ax.get_ylim()
            if y_scale == "log":
                ax.set_ylim(top=top * 1.08)
            else:
                span = top - bottom
                if span <= 0:
                    span = abs(top) or 1.0
                ax.set_ylim(top=top + span * 0.06)
        warnings.append(
            "Comparison annotations may still collide with the legend or title; "
            "inspect the exported figure."
        )

    if comparisons:
        y_scale = y_axis.get("scale", "linear")
        all_y = [value for ys in plot_y.values() for value in ys]
        if all_y:
            if y_scale == "log":
                data_span_v = (_to_value_space(max(all_y), y_scale)
                               - _to_value_space(min(all_y), y_scale))
            else:
                data_span_v = max(all_y) - min(all_y)
            if data_span_v <= 0:
                data_span_v = abs(max(all_y))
        else:
            data_span_v = 0.0
        if data_span_v <= 0:
            data_span_v = 1.0

        y_bottom, y_top = ax.get_ylim()
        if y_scale == "log" and y_bottom > 0 and y_top > 0:
            axis_span_v = math.log10(y_top) - math.log10(y_bottom)
        else:
            axis_span_v = y_top - y_bottom
        if axis_span_v <= 0:
            axis_span_v = 1.0

        placements = _plan_comparison_placements(
            comparisons, plot_x, plot_y, plot_yerr, plot_xerr, y_scale,
            axis_span_v, data_span_v)
        comparison_color = style.get("comparison_color", "#222222")
        comparison_lw = float(style.get("comparison_linewidth",
                                        max(0.8, style["line_width"] * 0.7)))
        needed_top = None
        for placement in placements:
            comp = placement["comp"]
            lx = placement["lx"]
            rx = placement["rx"]
            gap_v = placement["gap_v"]
            v = placement["v"]
            bracket_y = _from_value_space(v, y_scale)
            tick_bottom = _from_value_space(v - gap_v * 0.5, y_scale)
            label_y = _from_value_space(placement["label_v"], y_scale)
            bracket, = ax.plot(
                [lx, lx, rx, rx],
                [tick_bottom, bracket_y, bracket_y, tick_bottom],
                color=comparison_color, linewidth=comparison_lw,
                clip_on=False, zorder=5, solid_capstyle="butt",
            )
            bracket.set_gid(f"annotation_{comp['id']}_bracket")
            label = ax.text(
                (lx + rx) / 2.0, label_y, comp["label"]["text"],
                ha="center", va="bottom", color=comparison_color,
                fontsize=max(1.0, style["font_size"] - 1), clip_on=False,
                zorder=5,
            )
            label.set_gid(f"annotation_{comp['id']}_label")
            annotation_artists.extend([bracket, label])
            # Reserve a little room above the label so it is never clipped and
            # never reaches the title on a later layout pass.
            label_top_v = v + gap_v * 0.75
            label_top = _from_value_space(label_top_v, y_scale)
            if needed_top is None or label_top > needed_top:
                needed_top = label_top

        if needed_top is not None:
            y_max = y_axis.get("max")
            if y_max is not None:
                if y_scale == "log":
                    fits = needed_top <= float(y_max) * (1.0 + 1e-9)
                else:
                    tolerance = 1e-12 * max(1.0, abs(float(y_max)))
                    fits = needed_top <= float(y_max) + tolerance
                if not fits:
                    plt.close(fig)
                    raise ChartError(
                        "COMPARISON_AXIS_BOUNDS",
                        "The source-bound comparison does not fit within the explicit "
                        "y maximum. Review the authorized axis bounds or omit the annotation.",
                        {"y_max": y_max, "required_top": needed_top},
                    )
            else:
                current_top = ax.get_ylim()[1]
                if needed_top > current_top:
                    ax.set_ylim(top=needed_top)

    if style.get("grid", True):
        ax.grid(True, alpha=float(style["grid_alpha"]), linewidth=0.4)
        ax.set_axisbelow(True)

    title = spec["chart"]["title"]
    subtitle = spec["chart"].get("subtitle")
    # Measure with the actual renderer. Retain all words, including unspaced CJK.
    title_artist = ax.set_title(title)
    renderer = fig.canvas.get_renderer()
    max_width = fig.bbox.width * .80
    props = title_artist.get_fontproperties()
    def display_lines(text):
        for paragraph in text.splitlines():
            remaining = paragraph
            while remaining:
                lo, hi = 1, len(remaining)
                while lo < hi:
                    m = (lo + hi + 1) // 2
                    if renderer.get_text_width_height_descent(remaining[:m], props, False)[0] <= max_width:
                        lo = m
                    else:
                        hi = m - 1
                if lo < len(remaining):
                    # Balance a short last line while respecting the device width.
                    if len(remaining) < lo * 1.46:
                        split = len(remaining)//2
                        options = [i for i,v in enumerate(remaining[:lo+1]) if v==" " and i>=len(remaining)-lo]
                        if options:
                            lo = min(options,key=lambda x:abs(x-split))
                    gap = remaining.rfind(" ", 0, lo+1)
                    if gap > lo//2:
                        lo = gap
                yield remaining[:lo].rstrip()
                remaining = remaining[lo:].lstrip()
    title_artist.set_text("\n".join(display_lines(title + (f"\n{subtitle}" if subtitle else ""))))

    try:
        import warnings as _warnings
        with _warnings.catch_warnings(record=True) as layout_notes:
            _warnings.simplefilter("always")
            fig.tight_layout()
        if any("tight layout not applied" in str(w.message).lower() for w in layout_notes):
            warnings.append("Page too small for tight layout. Inspect label margins; enlarge the canvas where permitted.")
    except Exception:
        warnings.append("tight_layout failed; default spacing kept.")

    _resolve_annotation_collisions()

    ensure_dir(out_dir)
    paths = {}
    for fmt in chosen:
        path = os.path.join(out_dir, f"{filename}.{fmt}")
        if fmt == "png":
            # Agg PNG metadata accepts a limited key set.
            export_meta = {"Software": f"source-value-chart {SKILL_VERSION}"}
        else:
            export_meta = {"Title": title,
                           "Creator": f"source-value-chart {SKILL_VERSION}"}
        fig.savefig(path, format=fmt, dpi=style["dpi"], metadata=export_meta)
        paths[fmt] = path

    bindings, series_summary = _build_bindings(resolved)
    metadata = {
        "schema": "source-value-chart/binding@1",
        "skill_version": SKILL_VERSION,
        "chart_type": spec["chart"]["type"],
        "title": title,
        "source": table.summary(),
        "bindings": bindings,
        "comparisons": comparisons,
    }
    annotation_labels = [comp["label"]["text"] for comp in comparisons]
    if "svg" in paths:
        _inject_svg_metadata(paths["svg"], metadata)
    plt.close(fig)

    checks = _export_checks(paths, title, annotation_labels)
    if "svg" in paths:
        svg_check = next(c for c in checks if c["format"] == "svg")
        if not svg_check.get("native_text_present"):
            raise ChartError(
                "EXPORT_CHECK_FAILED",
                "SVG does not contain native text; text may have been outlined.",
            )
        if not svg_check.get("binding_metadata_present"):
            raise ChartError(
                "EXPORT_CHECK_FAILED",
                "SVG binding metadata was not embedded.",
            )
        if comparisons and not svg_check.get("annotation_text_present", True):
            raise ChartError(
                "EXPORT_CHECK_FAILED",
                "Comparison annotation label text was not found as native SVG "
                "text; refusing to present an unbound annotation.",
            )

    return {
        "artifacts": paths,
        "export_checks": checks,
        "bindings": bindings,
        "series_summary": series_summary,
        "table": table.summary(),
        "categories": categories,
        "comparisons": comparisons,
        "warnings": warnings,
        "metadata": metadata,
        "formats": chosen,
    }
