# apparatus-technical-route

**Version:** 1.2.0 · **Topic:** source-grounded experimental apparatus and
technical-route diagrams.

Builds a validated unit/stream/step graph, lays it out left-to-right by flow
order, and renders a layered editable SVG with legend and citations, plus PNG/PDF
exports and a `result.json` mirroring the case `output_contract`.

## Files

```
SKILL.md                     trigger + workflow + schema
README.md                    this file
scripts/drawkit.py           portable validator / SVG renderer / editor / exporter
scripts/run_case.py          case.json/task.md -> artifacts + result.json
scripts/smoke_demo.py        offline synthetic demo runner
fixtures/demo_graph.json     safe synthetic demo spec (invented apparatus)
references/CHECKLIST.md      topic review checklist
```

## Dependencies and discovery

- Python 3.8+ (`py -3` on Windows; `python` may be legacy Python 2).
- Core: **stdlib only** (validate, layout, SVG, edit, result.json).
- Preview export: discovered at runtime from `cairosvg`, `rsvg-convert`,
  `inkscape`, ImageMagick `magick`, headless `chromium`/`google-chrome`.
  Install e.g. `apt-get install librsvg2-bin` or `pip install cairosvg`.
- Fonts: SVG keeps text as `<text>` with a fallback stack; install
  `fonts-noto-cjk` for CJK in bitmap previews.

## Optional ports and steps (v1.2, backward compatible)

The source may explicitly name interfaces and step numbers. When it does, add
**optional** structured fields; when it does not, leave them out and nothing
changes.

```jsonc
"nodes": [{
  "id": "REACTOR",
  "step": 3,                                  // optional integer
  "ports": [                                  // optional list
    {"id": "FEED_IN", "direction": "in"},
    {"id": "PROD_OUT", "direction": "out"},
    {"id": "SAMPLE",  "direction": "both"}
  ]
}],
"edges": [{
  "id": "E3", "from": "REACTOR", "to": "SEP",
  "from_port": "PROD_OUT", "to_port": "FEED_IN"   // optional
}]
```

Rules enforced only when the fields are present:

- `from_port`/`to_port` must exist on the endpoint node (`E_FROM_PORT`,
  `E_TO_PORT`) and the direction must permit flow - out/both -> in/both
  (`E_PORT_FLOW`).
- For `rel: "sequence"` only, if both endpoints carry an integer `step`, the
  edge must run ascending (`E_SEQ_DIRECTION`); equal steps are a warning.
  `flow`/`transport` and `feedback`/recycles are never step-ordered.
- Invalid field shapes (`E_PORTS_TYPE`, `E_PORT_ID`, `E_DUP_PORT`,
  `E_PORT_DIR`, `E_NODE_STEP`) are reported with the node/edge `ref`.

### Parallel edges with declared ports

Two edges between the same ordered node pair are treated as **parallel only
when each explicitly declares a distinct `from_port`/`to_port` pair**. Those
edges get deterministic, separate routed endpoints and label positions so they
no longer draw the same `d` path or overlap, and the duplicate-edge identity
includes the exact port ids so they are not reported as `W_DUP_TRIPLE`
(malformed or unhashable port values are guarded and cannot crash validation).
Specs that declare no such parallel ports keep their original geometry
byte-for-byte.

Failures make the run `partial` but **do not discard the diagram**: the editable
SVG and any PNG/PDF are still written, and the issues are listed in
`validation.issues` plus a `port_audit` of every resolved endpoint
(`from_port`, `to_port`, resolved direction, `flow_ok`, `step_order`).

`validate` prints the audit. `run_case.py` also writes it to
`<output>/validation_report.json` and records the path under
`artifacts.validation_report`. These are helper evidence, **not** invented
`output_contract` keys. When ports/steps are used the SVG `<metadata>` records
them too; a spec that uses neither renders byte-identically to v1.1.

## Usage

```bash
# 1. author the spec from the real case (see SKILL.md)
# 2. validate
py -3 scripts/drawkit.py validate /app/work/spec.json
# 3. build outputs + result.json
py -3 scripts/run_case.py --input /input --output /app/output \
    --work /app/work --spec /app/work/spec.json
# 4. selective edit of an existing apparatus SVG
py -3 scripts/drawkit.py inspect original.svg
py -3 scripts/drawkit.py edit original.svg edits.json edited.svg
```

## Example (SYNTHETIC)

```bash
py -3 scripts/drawkit.py selftest
py -3 scripts/smoke_demo.py --out ../smoke/apparatus-demo
```

`fixtures/demo_graph.json` is an invented 6-step feed -> reaction -> separation ->
characterization route with an effluent branch. It is not a real apparatus and
must not be cited.

## result.json

`build_result` preserves **all** case `output_contract` keys, adds `case_id`, and
records `status`, `sources`, `uncertainty`, `change_record`, `validation`
(including `port_audit`), `artifacts`, `partial_notes`. No contract key is
fabricated.

## Local tests

Run `python3 scripts/drawkit.py selftest` and `python3 scripts/smoke_demo.py` from this package.

## Limitations

- Layered DAG layout, not a piping/engineering CAD solver; port-level geometry is
  represented by ordered anchors, not true port coordinates. Optional ports are
  validated and recorded as evidence, not drawn as separate port glyphs.
- Crossings are not globally minimised; dense recycle networks may need `pos`.
- Text width is estimated; inspect the rendered preview.
- PDF/PNG depends on a discovered renderer; otherwise run is `partial`.
- No OCR/PDF-layer parsing: use the text/tables the case supplies.

## Diagnostics

| Symptom | Check |
|---|---|
| arrow points backwards | swap `from`/`to`; feedback only for recycles |
| step numbers wrong | labels are free text; re-check against `task.md` |
| `E_SEQ_DIRECTION` | sequence edge must run ascending `step` |
| `E_FROM_PORT` / `E_TO_PORT` | port id not declared on that node's `ports` |
| `E_PORT_FLOW` | in-only port used as source, or out-only as target |
| branch looks merged | ensure distinct edges share the correct source id |
| `status: partial` no preview | install a renderer; see `exports.notes` |
| label clipped | raise node `wrap`/`min_w` or set `pos` |
| edit id missing | `drawkit.py inspect <svg>` |

## 本轮变化与复核

新增独立工单和图稿对照，核对遗漏、反向连线、接口、步骤与分支。合成检查共 14 项。真实入口能把反向边定位到具体项目并保留部分成果。

绘制前单独从来源抄录工单，勿由成图反推。required_parts 和 forbidden_parts 列出 ID，edges 按 from、to、rel、from_port、to_port 记录已知条件，source 保留定位，steps 为 ID 到步骤号的映射，parallel_branches 列出并联分支。传入 --expected，只有工单列全所有连线才加 --strict。结果见 work_order 和 validation_report。只对结构化图稿进行对应检查。外来 SVG 仍要核对实际修改元素和两端位置。合成例可运行 `python scripts/run_case.py --input fixtures --spec fixtures/demo_graph.json --expected fixtures/expected.json --strict --output demo-out --work demo-work`。

## 核对实际落点

成稿后看 validation_report 中 validation.rendered_connections。每条路径都应接到声明的两端，from_port、to_port 必须与工单一致。脚本从本工具的 SVG 检查连线是否穿过节点，并核对端点、终止符方向和接口标识。自动排版会根据连线标签宽度预留列间距。固定坐标仍按原件保留。曲线、自环及非矩形轮廓要在预览中核对。端口标识只说明连接关系，若材料指定物理接口位置，须在图上单独标明。复核导出后被编辑的本工具原生图，可用 python scripts/verify_wires.py graph.json drawing.svg。

用合成案例检查六条连接。错端点、端口改名、箭头反向都会触发对应边的提示。
