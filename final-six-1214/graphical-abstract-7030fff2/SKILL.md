---
name: graphical-abstract
description: Build or edit a source-grounded, single-page graphical abstract. Use when a task needs the research question, approach, key result and conclusion compressed into one coherent visual story with true entities, correct causal reading order, real data encoding and legend, a layered editable SVG with selectable text, checked PNG/PDF export, and a result.json mirroring the case output_contract. Also use for selective source-preserving edits of an existing graphical abstract SVG.
---

# Graphical abstract

## 本次修订的用法

[本题的 GitHub 公开目录](https://github.com/studentlzy-spec/zzu-p2-skills/tree/main/final-six-1214/graphical-abstract-7030fff2)。提交材料中的 `GITHUB_URL.txt` 指向固定提交。运行时仅使用本地文件。

先分清新制、改图。对有明确主结论和一组同单位可比值的单页摘要，在 Skill 根目录按 `fixtures/story.json` 填写自己的 /app/work/story.json。用 question、method、result、conclusion 各写一句，boundary 写适用条件和未验证部分。references 中每个 ref 对应原始文件、页码或段落及可核验原句。points 只录原文可核的值、组名和引用，统一 unit。无定量比较时省略 points，改写 detail 描述观察。请逐一核实标题中的派生量、分母和比较方向。

`python3 -B scripts/story.py /app/work/story.json --input /input --output /app/output`

检查 diagram.svg 的文字 ID、共同零点、正负方向、量值长度比、证据对应和缩略图可读性。打开同一源导出的 PNG 与 PDF，确认边界条件可读。多分支或需要实体连线的摘要用下文 `scripts/run_case.py`。原 SVG 局部修改应沿用原对象，按 ID 改 tspan，保留行距与未修改对象。对比前后图层、文字、图例和数值。禁止用新模板覆盖原有编辑任务。

按实际工单逐项核对 /app/output/result.json 的 case_id、output_contract 原字段、类型、对象和文件路径。未确认项记录在例外中。下列示例只供本地复现，不可替代输入材料。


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
