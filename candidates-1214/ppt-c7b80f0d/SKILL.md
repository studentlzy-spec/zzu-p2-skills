---
name: paper-to-deck
description: Turn a provided paper PDF or paper-derived research material into an evidence-anchored, editable academic deck (pptx) using the case's own master/layout template. Use for "论文转学术 PPT" / paper-to-slides tasks - extract the paper main line (question, method, key results, limitations), plan a claim-per-page narrative order, bind every page to a figure/table/section anchor, write real native speaker notes, and prepare a rendered preview for inspection. Do not use it to write the science, draw new charts, or polish prose.
---

# Paper to academic deck (paper-to-deck)

[GitHub 公开作品](https://github.com/studentlzy-spec/zzu-p2-skills/tree/main/candidates-1214/ppt-c7b80f0d) · 交付包内 GITHUB_URL.txt 指向本次固定版本。来源与改动见 ORIGIN.md。

## 在原稿上定点修订

当工单要求在已有 PPTX 内精确改字时，全局设 mode 为 edit，build 和 verify 都追加 --original 起始稿.pptx。逐页保留原版式序号、成稿目标文字和实际来源。只在授权页填 edits，每项写 shape_id、before、after、reason。备注对象另指定 part 为 notes。不修改的页省略 edits。形状 ID 来自起始稿，文字必须在该对象内唯一匹配，前后文、其他形状、母版、未改页和媒体保持原状。原稿需与指定模板同源，改页数、重建图表或换母版需单独迁移。跨行、域、链接和签名冲突应转人工处理。输出后检查 build.json 的 original_parts 和 result.json 的 change_record，再完成逐页复核。

## 本次修订的用法

每页 evidence 另含 strength 表达证据强度，values 列出须同时出现在引文和页面的数值与单位。原图裁切为独立图像，文字可编辑。需要对数据再作图时另交原表与可编辑图表，不把截图宣称为原生数据图。

先读原始工单、实际材料及 output_contract。文件放在工作区，正式结果写入 /app/output。需要从模板新建时按下方流程操作。若工单要求保留原稿、原图表或复杂动画，在原件副本上逐项修改，勿用新建模式替代。

1. 运行 `python scripts/ppt_kit.py inspect "$T"` 确定模板 T 的母版、版式序号和实际占位符。计划 JSON 的 case_id、slide_count、pages 对应原任务。每页写 role、title、bullets 数组、notes、evidence、从 0 起算的 master_index 和 layout_index。按模板实际 idx 分配 title_idx、body_idx、figure_idx，禁止复用同一个槽位。evidence.page 为本页页码，claim 是主张，source 是上屏或备注里的来源标识，source_page 是 PDF 物理页码，quote 为该页能找到的短引文。must_show 逐条列出图号、单位和限定词。引用图用 evidence.clip 给出该 PDF 页上的 [x0,y0,x1,y1] 点坐标，确认裁切覆盖坐标轴、单位与图例。扫描件无法可靠抽字时，保留不确定性并人工核对。
2. 在 Skill 根目录设置 T 为模板路径、P 为原论文 PDF 路径，按工单生成 /app/work/plan.json。依赖 Python 3.10+、python-pptx、Pillow、PyMuPDF 和 LibreOffice 或 PowerPoint。

```sh
set -- --spec /app/work/plan.json --case /input/case.json --source "$P" --template "$T" --out /app/output
python scripts/deliver.py build "$@"
python scripts/deliver.py verify "$@"
```

3. 首轮 verify 用 LibreOffice 导出，已有同版原生 PDF 时加 --pdf 路径。首次导出后保留 partial 并产生 review-template.json。比对实际 PNG、PDF、原图和讲稿，复制此文件到 /app/work/review.json，在每页 observation 记录可见事实与问题，将剩余问题填入 unresolved，保持摘要值不变。再执行 `python scripts/deliver.py verify "$@" --pdf /app/output/presentation.pdf --review /app/work/review.json`。其他文件名按 deck_name 替换。检查 proof.json、result.json 的 exceptions，未映射的工单字段需基于真实证据在计划 fields 补齐。超出模板能力的内容应留在限制说明里。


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
