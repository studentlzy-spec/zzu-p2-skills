# editable-relationship-schematic

**Version:** 1.1.0 · **Type:** SKILL package · **Topic:** source-grounded editable
relationship / evidence schematic.

Turns real case material into a validated, typed entity-relationship graph and
then into a layered, editable SVG with legend and citations, plus PNG/PDF
exports and a `result.json` that mirrors the case `output_contract`.

## Files

```
SKILL.md                     trigger + workflow + schema
README.md                    this file
scripts/drawkit.py           portable validator / SVG renderer / editor / exporter
scripts/run_case.py          case.json/task.md -> artifacts + result.json
scripts/smoke_demo.py        offline synthetic demo runner
fixtures/demo_graph.json     safe synthetic demo spec (invented, not a study)
references/CHECKLIST.md      topic review checklist
```

## Dependencies and tool discovery

- Python 3.8+ (on Windows invoke `py -3`, because `python` may be Python 2).
- Core (validate, layout, SVG, selective edit, result.json): **standard library
  only** - no pip install required.
- Raster/PDF export: none is required to produce the editable SVG. At runtime
  the tool **discovers** any of: `cairosvg` (Python module), `rsvg-convert`,
  `inkscape`, ImageMagick `magick`, headless `chromium`/`google-chrome`.
  - Debian/Ubuntu: `apt-get install librsvg2-bin` (rsvg-convert) or
    `apt-get install inkscape`; or `pip install cairosvg`.
  - Verify: `py -3 -c "import drawkit,json;print(json.dumps(drawkit.discover_renderers()))"`
    from `scripts/`.
- Fonts: SVG text stays text and uses a fallback stack
  (`DejaVu Sans, Noto Sans, Noto Sans CJK SC, Arial`). Install `fonts-noto-cjk`
  if CJK labels must render in the bitmap preview. No font is embedded by this
  stdlib SVG path.

## Application

1. Read `/input/case.json` and `/input/task.md`; extract entities, relations and
   evidence anchors yourself (this is the scientific judgement step).
2. Write `/app/work/spec.json` in the schema in `SKILL.md`.
3. Run:
   ```bash
   py -3 scripts/run_case.py --input /input --output /app/output \
       --work /app/work --spec /app/work/spec.json
   ```
4. Inspect `/app/output/*.png` / `*.pdf` (same source as the SVG) and check the
   `result.json` status.

### Selective / source-preserving edit

```bash
py -3 scripts/drawkit.py inspect original.svg        # discover ids
# edits.json: [{"id":"text-N3","text":"new label"},
#              {"id":"node-N3","attrs":{"fill":"#fde68a"}}]
py -3 scripts/drawkit.py edit original.svg edits.json edited.svg
```
Only targeted ids change; all other elements, ids, classes and metadata are
byte-preserved.

## Example (explicitly a SYNTHETIC demo)

```bash
py -3 scripts/drawkit.py selftest
py -3 scripts/smoke_demo.py --out ../smoke/relationship-demo
```

`fixtures/demo_graph.json` is an invented teaching example ("treatment X",
"mediator M", sources `S1`/`S2`). It is not a real study and must not be cited.

## result.json

`drawkit.build_result` copies **every key present in the case
`output_contract`** unchanged (then fills the artifact paths where the key name
matches), and always includes `case_id`, `status`, `sources`, `uncertainty`,
`change_record`, `validation`, `artifacts`, `partial_notes`. It does not invent
contract keys.

## Limitations

- Layout is a deterministic layered DAG heuristic, not a general graph-drawing
  solver; very dense cyclic graphs may need manual `pos` overrides.
- Text metrics are estimated (CJK-aware), so uncommon fonts can still shift;
  always inspect the rendered PNG/PDF.
- Crossings are not globally minimised.
- PDF export depends on a discovered renderer; if none exists the SVG is still
  valid and the run is reported `partial`.
- Does not read PDF content layers or OCR; use whatever text/source the case
  provides.

## Diagnostics

| Symptom | Check |
|---|---|
| `E_EDGE_FROM/TO` | edge endpoint id not in `nodes` |
| `E_EDGE_REL` | relation not in the allowed set |
| `W_LEGEND_MISSING` | add the relation to `legend` |
| `W_TEXT_OVERFLOW` / `W_OVERLAP` | raise `wrap`, `min_w`, or set `pos` |
| `status: partial`, no PNG | `discover_renderers()` empty; install one renderer |
| edit `missing` id | run `inspect` to see actual ids |

Set `PYTHONIOENCODING=utf-8` on Windows if console output garbles CJK.

## Post-render audit

`scripts/integrity.py` checks declared evidence anchors and compares the
resulting editable SVG with graph nodes, connector endpoints and relation
classes. A localized edit also reports unrelated SVG changes. Use the report
to review the actual source and rendered previews. A failed check retains the
draft SVG and identifies what remains unresolved.

## 本轮变化与复核

增加正交绕线和输出路径复核，保留通畅的原连接。四种合成测试覆盖直连、无关节点、正向与反向跨越障碍。

在工单明确实体位置时保留 pos，连接按真实来源写 from、to、rel 和 evidence。脚本保留已有清晰走线，遇到挡路的节点时按矩形边界搜索折线并预留端口间距。看 result.json 的 integrity.blocked_routes，若有条目则调大间距重绘。自环、文字遮挡和多边交叉仍需目检。运行 `python examples/test_routes.py` 可复核对齐三节点时的绕线。

## 复查可见文字和箭头

先检查 result.json 的 integrity.marks。它把成稿中可选中的标签、分行、节点填色、边型和箭头方向与输入图谱比对。标识相同的对象也可能写错。出现差异时按报告里的 ID 回到原材料确认，再修改图谱并重导。额外复核图例、区间、单位、缩放和人工标注。脚本只解释本工具生成的原生图，外部 SVG 走保留原结构的局部修改流程。可用 python examples/test_marks.py 重放。

六节点示例核对 20 项，能捕获换字、换色、关系类型变化、箭头缺失与方向错误。路径检查已考虑 SVG 坐标保留一位小数时的舍入差。
