---
name: graphical-abstract
description: Build or edit a source-grounded, single-page graphical abstract. Use when a task needs the research question, approach, key result and conclusion compressed into one coherent visual story with true entities, correct causal reading order, real data encoding and legend, a layered editable SVG with selectable text, checked PNG/PDF export, and a result.json mirroring the case output_contract. Also use for selective source-preserving edits of an existing graphical abstract SVG.
---

# Graphical abstract

[GitHub 公开作品](https://github.com/studentlzy-spec/zzu-p2-skills/tree/main/candidates-1214/graphical-abstract-7030fff2) · 交付包内 GITHUB_URL.txt 指向本次固定版本。来源与改动见 ORIGIN.md。

## 本次修订的用法

先建立四段带来源的叙事，再绘图。四段式任务按 fixtures/story.json 从原文独立写出完整上图文字、证据 ID、短引文、行段、结果值与单位、结论适用范围。file 相对输入根目录，PDF 增加从 1 开始的 page，使用 PyMuPDF 抽字，lines 取该页行号。用 --story 同步校验生成或编辑后的真实文字与位置，查看 story-map.json。纵向填 reading=vertical，折线阅读填 custom 并目检。无量化结果时写明 qualitative_reason。外部 SVG 没有 text- 和 node- 标识时用原 ID 局部编辑，人工记录四段证据，不重绘整张图。

合成示例命令为 `python scripts/run_case.py --input fixtures --spec fixtures/demo_graph.json --story fixtures/story.json --work work-demo --output out-demo`。正式运行把所有示例路径换为实际工单与工作目录。


Compress the real study into **Question -> Approach -> Key result -> Conclusion**
without inventing any value, entity or citation.

## When to use / when not to

Use for: journal/funder single-page graphical abstracts, visual summaries of a
study, and multi-panel one-page storyboards whose panels must be traceable and
editable.
Do not use for: statistics, experimental design, manuscript writing, or
decorative illustration.

## Runtime inputs

- `/input/case.json` - authoritative; read `case_id`, `output_contract`, sources.
- `/input/task.md` - the work order; read before drawing.
- Abstracts, result tables, figures, or an initial SVG the case points to. Read
  the actual file. Every number shown must exist in the source; if it is absent,
  omit it and record the gap under `uncertainty`.

## Workflow

1. **Pick the four beats** from the source: question, approach/method, key
   result(s), conclusion. Put anything that belongs only in the caption into
   `uncertainty`/notes instead of the canvas.
2. **Map real entities and values.** Every panel item gets an evidence anchor.
   Any quantitative label (e.g. removal %, fold-change, n) must be copied
   exactly, with its unit, or omitted. Never synthesise a result number.
3. **Choose visual channels deliberately**: position for reading order, fill
   colour for category/level, and put the mapping in `encodings` so the legend is
   checkable. Do not encode two different meanings with the same channel.
4. **Write** `/app/work/spec.json`, one `group` per panel.
5. **Validate** and fix:
   `python3 scripts/drawkit.py validate /app/work/spec.json`
6. **Render/export/result:**
   `python3 scripts/run_case.py --input /input --output /app/output --work /app/work --spec /app/work/spec.json`
7. **Inspect the real PNG/PDF** at print scale: reading order is unambiguous, the
   focus panel stands out, all numbers/units match the source, legend matches the
   encoding, no clipped text, colour still readable in greyscale.
8. **Selective edit** to preserve an original layout: `inspect` -> edits JSON ->
   `edit`.

## Spec schema

```json
{
  "title": "...", "subtitle": "scope / condition / demo marker",
  "kind": "graphical_abstract", "require_evidence": true,
  "nodes": [{"id": "R", "label": "Key result:\n85% removal\n(unit/condition)", "type": "question|method|result|conclusion|entity", "evidence": "S2", "fill": "#93c5fd"}],
  "edges": [{"id": "E2", "from": "M", "to": "R", "rel": "sequence|causal|association|activation|inhibition", "label": "yields", "evidence": "S2"}],
  "groups": [{"id": "P3", "label": "3  Key result", "nodes": ["R"]}],
  "legend": [{"rel": "causal", "text": "approach -> result"}],
  "encodings": [{"value": "#93c5fd", "label": "what the colour means in the data"}],
  "citations": [{"id": "S1", "text": "real source location"}]
}
```

## Honest status

`ok` only with zero validation errors and requested previews. Missing value,
ambiguous result, encoding/legend mismatch, missing renderer or an unapplied edit
=> `partial` with an explicit note. A graphical abstract must never show a
fabricated number, significance level, citation or condition.

## Quality bar

`references/CHECKLIST.md`: four beats present, entities/values traceable,
encoding matches legend, reading order clear, real `<text>` SVG, inspected
preview, honest `result.json`.

Always inspect the rendered file: a PNG/PDF from a fallback renderer can omit
unsupported visual details even when the source parses. Compare each drawn
arrow and symbol against the editable SVG, and check text clipping and font
substitution. Repair or mark partial if the inspected preview is incomplete.
Treat contract descriptions as schema instructions. Fill the actual values
from this case, and leave unknown values explicitly unresolved.
