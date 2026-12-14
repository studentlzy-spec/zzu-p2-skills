# paper-to-deck skill package

- **Package id:** `ppt-c7b80f0d`
- **Version:** 0.1.0 (2026-12)
- **Topic:** 论文转学术 PPT - organize pages, keep evidence mapping.
- **License:** text-only, no binaries shipped. Assets generated at runtime.

## What it is
A narrowly targeted, text-only Skill that turns one paper into an editable,
template-based academic deck whose every page carries a paper anchor and real
speaker notes. It ships one shared python-pptx helper (`scripts/ppt_kit.py`)
plus synthetic fixtures and an exact invocation example.

## Dependencies / discovery
- Python 3.9+ (on Windows use the `py -3` launcher; `python` may be legacy 2.x).
- `python-pptx >= 0.6.21`:
  ```
  py -3 -m pip install python-pptx
  ```
- PDF text extraction: use whatever is preinstalled (`pdfplumber`, `pymupdf`)
  or the extraction already present in `task.md`. The helper does not parse PDFs.
- Rendering / preview: LibreOffice (`soffice --headless --convert-to pdf`) or a
  preinstalled equivalent advertised in `environment/resources.yaml`.
- Discover the actual tools at runtime; do not assume they exist.

## Application
1. Inspect the real template: `py -3 scripts/ppt_kit.py inspect <tpl.pptx>`.
2. Read the paper, build the main line and the per-page evidence map.
3. Write `spec.json` (pages with layout/title/bullets/picture/notes/evidence).
4. Build: `py -3 scripts/ppt_kit.py build --template <tpl> --spec spec.json --out out.pptx`.
5. Render to PDF/PNG and inspect visually; record versions.

## Example
`examples/example_invocation.md` runs the whole chain on `fixtures/` and prints
a real command sequence. The fixture paper is synthetic and safe (lettuce
germination under light - no hazardous material).

## Diagnostics
- `py -3 scripts/ppt_kit.py check-evidence fixtures/evidence_map.json`
- `py -3 scripts/ppt_kit.py inspect <deck.pptx>` (layout/placeholder audit)
- `py -3 scripts/ppt_kit.py diff <v1.pptx> <v2.pptx>`
- Smoke: `py -3 ../smoke/smoke_test.py --mode paper-to-deck`

## Limitations
- No rendering inside this package; overflow is a documented estimate.
- No chart / SmartArt / equation editing - reference the original figure.
- Does not produce science, metrics or citations; only organizes given material.
- Font substitution can only be detected after a real LibreOffice render.

## 本轮变化与复核

复用源版本的原生占位符写入流程，增加母版、版式与槽位选择，绑定论文页码、数值、图版和讲稿。三页合成稿已由 PowerPoint 导出并逐页核对。错误页码、无效母版和错误标题槽均可定位。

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
