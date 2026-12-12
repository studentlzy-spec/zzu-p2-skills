---
name: scientific-chart-builder
description: Use when a task needs chart generation, axis and unit validation, uncertainty bars, log-scale checks, missing-value handling, or point-to-source traceability.
---

## 本题调用顺序

每个数据点关联原始行和 SVG 图元。误差类型、横轴种类和单位以原表为准。多系列柱形图按组错开，缺测折线断开，避免隐含插值。

先读 DELIVERY.md，在实际安装目录运行命令，按 /input/case.json 与 /input/task.md 的明确约束调整文件名和参数。示例数据不可替代实际输入。

# Scientific Chart Builder

Generate a chart from real tabular data and keep every plotted number traceable to its source row. Do not invent data, units, or measurements.

## When to use

- A task supplies a CSV or a table plus a request for a line, scatter, or bar chart.
- The output must remain editable (SVG text is real text) and also ship as PDF/PNG.
- A reviewer must be able to see which CSV rows produced which plotted series.

## Inputs to read first

Read the actual task, contract, and data file. Confirm the CSV delimiter, headers, units, missing-value tokens, and whether uncertainty columns are absolute magnitudes. Never infer values from file names or domain labels.

## Workflow

1. Put a spec next to the CSV. The `csv` path is resolved relative to the spec file unless absolute.
2. Describe columns exactly as they appear, then run:

   `python scripts/chart.py spec.json output_dir`

3. Read `output_dir/chart-audit.json` before accepting the figure.
   - `source.sha256` proves which input was used.
   - `series[].rows` maps chart points to source row numbers; `series[].gids` / `gids_found` map series to real SVG element ids.
   - `exclusions` lists rows dropped for missing or non-finite values or for non-positive values on a log scale. Rows are never zero-filled.
   - `omissions` lists points kept while an uncertainty was dropped, with the reason.
   - `checks` records reopen results for SVG, PDF, and PNG.
4. If status is `partial`, explain the listed gaps. If `failed`, fix the spec or input; do not fabricate the missing data.
5. For surgical SVG edits and the final `result.json`, follow the supplementary `DELIVERY.md` in this Skill.

6. 柱形分组：多系列时核对 audit 中各行 draw_x 与 bar_width，确认组内柱体围绕真实类别坐标中心对称错开，而非各自偏移。
7. 误差与来源：error_type 仅为标签，误差值按原样绘制；逐行核对 rows[].error 与 CSV 原始串，并比对 source.sha256 与被用文件一致，omissions 原因不得改写。
8. 缺失行：折线只在相邻映射行号不连续时断线，核对每处缺口对应 exclusions，防止缺测被连成隐含插值。
9. 新目录复验：在 Skill 目录运行 `python3 scripts/chart.py spec.json run2`，检查新目录 chart-audit.json 的 checks 均为 ok、status 与 gids_found 覆盖全部系列。
10. 修复检查：status 为 partial 时定位首个 unresolved 或 exclusion，改 spec 后另建目录重跑，比对两次 sha256 与行映射，确认问题真正消解。 

## Spec

```json
{
  "csv": "demo.csv",
  "x": "month",
  "xlabel": "Month",
  "ylabel": "Tasks completed",
  "xunit": "",
  "yunit": "",
  "series": [
    {"y": "completed", "label": "Team A", "error": "sd", "error_type": "sd"}
  ],
  "kind": "line",
  "title": "Synthetic demo: monthly task throughput",
  "yscale": "linear",
  "dpi": 150
}
```

`kind` is `line`, `scatter`, or `bar`. `yscale` is `linear` or `log`. `error` and `error_type` are optional; `error_type` is a descriptive label only, not a computation.

## Rules and limits

- Uncertainty values are plotted as supplied; this skill does not recompute SD, SEM, or CI.
- Bar charts always use a zero baseline. Bars plus a log y-axis are rejected because that combination has no valid baseline.
- Log scales require strictly positive y values; non-positive rows are excluded and recorded.
- Categorical x values are drawn in first-seen order.
- SVG uses `svg.fonttype=none` so labels stay selectable/editable. Font fallback lists DejaVu Sans, Noto Sans CJK SC, Microsoft YaHei, SimHei, Arial. Check the audit for the effective list; missing CJK fonts can still render boxes.
- PDF uses embedded TrueType fonts (`pdf.fonttype=42`).
- A `partial` result is honest and preferred over silent zero-fill or invented points.
