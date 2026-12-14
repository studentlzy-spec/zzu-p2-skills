---
name: paper-to-deck
description: Turn a provided paper PDF or paper-derived research material into an evidence-anchored, editable academic deck (pptx) using the case's own master/layout template. Use for "论文转学术 PPT" / paper-to-slides tasks - extract the paper main line (question, method, key results, limitations), plan a claim-per-page narrative order, bind every page to a figure/table/section anchor, write real native speaker notes, and prepare a rendered preview for inspection. Do not use it to write the science, draw new charts, or polish prose.
---

# Paper to academic deck (paper-to-deck)

## 本次修订的用法

[本题的 GitHub 公开目录](https://github.com/studentlzy-spec/zzu-p2-skills/tree/main/final-six-1214/ppt-c7b80f0d)。提交材料中的 `GITHUB_URL.txt` 指向固定提交。运行时仅使用本地文件。

对指定论文和目标模板，优先走下面的一次构建和导出复核。先读工单和论文全文，确认听众、时限和页数，检查实际模板。按 `examples/prepare_demo.py` 中 pages 的结构另写 /app/work/plan.json。每页安排一个听众要记住的主张，把关键比较、对照条件和结果放在同一视野。讲稿补充理由、限制和过渡，不能只重复标题。

- 顶层填写 audience、seconds、slide_count、pages。各页使用 title、bullets、notes、seconds、evidence。master_index、layout_index 从 0 起，slots 使用真实占位符 idx。不要按形状序号猜槽位。
- evidence 包含 claim、source、从 1 起的物理 pdf_page 和本页可匹配的 quote。values 逐项列原文数值和单位，另在讲稿解释派生量的算式。取原图用 clip 的 PDF 点坐标 [左,上,右,下]，保留比例尺和图注。可编辑原生表格用 table.headers 与 table.rows，must_show 列出导出后必须出现的文字。不得把相关性改写成因果。
- 从 Skill 目录运行，替换为实际路径。若缺少 LibreOffice，将 `run` 换为 `build`，另用可用渲染器从这份 PPTX 导出 PDF，再用同一参数执行 `verify` 并追加 `--pdf 实际路径`。未完成渲染时保留 partial。

```sh
python3 -B scripts/compose.py run --case /input/case.json --paper /input/artifacts/paper.pdf --template /input/artifacts/target-template.pptx --spec /app/work/plan.json --work /app/work/build --out /app/output
```

核对 map.json、每页 PNG、原生备注和 result.json。图表中小字、单位、图例与剪裁边缘要放大看。例外逐个修复。其他材料提取、模板检查与单步处理见下文 ppt_kit.py。

按实际工单逐项核对 /app/output/result.json 的 case_id、output_contract 原字段、类型、对象和文件路径。未确认项记录在例外中。下列示例只供本地复现，不可替代输入材料。


Convert one paper (or already-extracted research material) into a *speakable*,
*verifiable*, *editable* academic deck. The unit of design is the **page claim**,
not the paragraph.

## When to use
- The task says 论文转学术 PPT / paper to slides / 学术汇报幻灯片.
- Input is `/input/case.json` + `task.md`, plus the actual paper PDF/material
  and an assigned template (`.pptx` / `.potx`) under `/input`.
- Output must be an editable `.pptx` built on the **given** master/layouts,
  with per-page evidence anchors and a PDF/PNG preview.

Do **not** use for: literature review writing, scientific figure design,
academic prose polishing, or generating results the paper does not contain.

## Read the actual environment first
Locate this SKILL.md in the loaded Skill directory, normally /skills/weekly-skill.
Set `SKILL_DIR` to its absolute parent path and use the runtime's `python3`
interpreter. Work in `/app/work`; create `/app/output` before writing.
Inspect the actual files:
```
python3 "$SKILL_DIR/scripts/ppt_kit.py" inspect /input/<template>.pptx
python3 "$SKILL_DIR/scripts/ppt_kit.py" theme   /input/<template>.pptx
```
Parse the PDF yourself (e.g. `pdfplumber`/`pymupdf` if present, otherwise use the advertised PDF text extractor. Inspect actual page renders for tables, OCR, multipanel captions and formulas). Record page/section/figure/table
coordinates as you go; they become the evidence anchors.

## Workflow
1. **Main line.** From the paper, write a 4-6 beat skeleton:
   *problem -> gap -> method -> key results -> limitations -> takeaway*.
   Each beat is one page claim expressed as a sentence.
2. **Page plan.** One claim per page; 2-5 support bullets; decide which
   figure/table belongs to which page. Keep the assigned audience, time and
   slide-count budget from `case.json`/`task.md` fixed.
3. **Evidence map.** Produce a JSON map with one row per page:
   `{"page": n, "claim": "...", "source": "Fig.2 / Sec.3.4 / Table 1", "strength": "..."}`.
   Validate it:
   ```
   python3 "$SKILL_DIR/scripts/ppt_kit.py" check-evidence evidence_map.json
   ```
4. **Build the deck** on the real template:
   ```
   python3 "$SKILL_DIR/scripts/ppt_kit.py" build --template /input/tpl.pptx --spec spec.json --out /app/output/deck.pptx
   ```
   `spec.json` is an object with a `pages` array, each with `layout` (title/section/content/
   two_content/title_only), `title`, `bullets`, optional `picture` (real figure
   crop, contained not stretched), `notes`, and the page's `evidence` row.
5. **Native notes.** Every page gets a `notes` array written for speaking
   (transition, emphasis, expected question) - never a copy of the on-slide text.
6. **Render + check.** Export to PDF/PNG (LibreOffice or the advertised
   equivalent) and confirm the pptx matches the render. Record fonts, template
   and file versions. Copy values using their stated denominator, uncertainty
   and metric definition. A nonsignificant result only supports a bounded
   statement about the observed comparison. Match exact slide count and the
   rendered content to every row of the evidence map. If the template has
   placeholder examples, use its layouts but replace the sample slides.

## Output contract (per case)
Keep the case's own `output_contract` keys; do not invent a shadow schema.
Minimum honest payload under `/app/output`:
- `deck.pptx` (real, editable, template-based) + rendered `deck.pdf` / PNG
- `evidence_map.json` (page -> source anchor)
- `result.json` with `case_id`, status, sources, uncertainty, change records.

## Inputs / outputs
- In: paper PDF/material, assigned template, `/input/case.json`, `task.md`.
- Out: editable `.pptx`, PDF/PNG preview, evidence map, notes, `result.json`.

## Invocation (exact, SAFE synthetic example)
See `examples/example_invocation.md`. Fixtures live in `fixtures/`.

## Limitations (honest)
- Overflow reporting is an **estimate**; confirm on the rendered PDF/PNG.
- Charts/SmartArt/equations are not edited by this skill; keep the original
  figure image and note the limitation instead of flattening the meaning.
- The skill never fabricates data, citations, metrics or answers. Missing
  material must be reported as missing/partial, not filled in.
