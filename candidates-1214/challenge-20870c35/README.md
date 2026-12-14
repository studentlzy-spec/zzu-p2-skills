# evidence-based-report-organization skill package

- **Package id:** `challenge-20870c35`
- **Version:** 0.1.0 (2026-12)
- **Topic:** 学术汇报内容组织 - organize pages around audience, time and evidence.
- **License:** text-only, no binaries shipped. Assets generated at runtime.

## What it is
A narrow Skill that turns source material into a *purpose-built* talk: a fixed
goal/audience/time/slide budget, a claim-per-page narrative order with evidence
anchors and confidence labels, and a Q&A backup plan - then builds an editable
deck with native notes. Ships the shared python-pptx helper
`scripts/ppt_kit.py` (with `check-plan` + `check-evidence`).

## Dependencies / discovery
- Python 3.9+; Windows uses `py -3` (`python` may be legacy 2.x).
- `python-pptx >= 0.6.21`: `py -3 -m pip install python-pptx`.
- Preview: LibreOffice `soffice --headless --convert-to pdf` or advertised peer.
- Discover tools at runtime; do not assume they exist.

## Application
1. Read the fixed audience/duration/slide-count from `case.json` / `task.md`.
2. Write `org_plan.json` and `evidence_map.json`; validate both with the helper.
3. Write `spec.json` in the page order chosen, with notes and evidence per page.
4. Build, render, and visually inspect.
5. Record changes and uncertainty in `result.json` (keep original contract keys).

## Example
`examples/example_invocation.md` validates the fixture plan and builds a deck
from `fixtures/`. Fixture material is synthetic and safe.

## Diagnostics
- `py -3 scripts/ppt_kit.py check-plan fixtures/org_plan.json`
- `py -3 scripts/ppt_kit.py check-evidence fixtures/evidence_map.json`
- `py -3 scripts/ppt_kit.py inspect <deck.pptx>`
- Smoke: `py -3 ../smoke/smoke_test.py --mode organization`

## Limitations
- Plan/evidence checks are structural (presence + budget), not scientific review.
- Overflow is an estimate; a real render is required for layout truth.
- No invented citations, data or formal answers.

## 本轮变化与复核

把听众、叙事取舍、逐页秒数、问答和证据写进真实讲者备注并回读。合成稿按主讲 80 秒、问答 30 秒和机动 10 秒分配，改为 119 秒总时长时检测到不一致。

在计划中用 audience 和 goal 定义听众要做的决定。每页写 seconds、why、limit、transition、notes，备份页设 backup=true 且 seconds=0。slot_seconds 必须等于主讲页合计加 qa_seconds 和 buffer_seconds。qa_prep 为对象数组，每项有 question、answer_point、source、limit 和能展示证据的 page。用讲稿先演练，超时先删次要内容，再精简主张，保留边界。无论文 PDF 时从下方命令去掉 --source 及其值，按原材料核验来源。

先读原始工单、实际材料及 output_contract。文件放在工作区，正式结果写入 /app/output。需要从模板新建时按下方流程操作。若工单要求保留原稿、原图表或复杂动画，在原件副本上逐项修改，勿用新建模式替代。

1. 运行 `python scripts/ppt_kit.py inspect "$T"` 确定模板 T 的母版、版式序号和实际占位符。计划 JSON 的 case_id、slide_count、pages 对应原任务。每页写 role、title、bullets 数组、notes、evidence、从 0 起算的 master_index 和 layout_index。按模板实际 idx 分配 title_idx、body_idx、figure_idx，禁止复用同一个槽位。evidence.page 为本页页码，claim 是主张，source 是上屏或备注里的来源标识，source_page 是 PDF 物理页码，quote 为该页能找到的短引文。must_show 逐条列出图号、单位和限定词。引用图用 evidence.clip 给出该 PDF 页上的 [x0,y0,x1,y1] 点坐标，确认裁切覆盖坐标轴、单位与图例。扫描件无法可靠抽字时，保留不确定性并人工核对。
2. 在 Skill 根目录设置 T 为模板路径、P 为原论文 PDF 路径，按工单生成 /app/work/plan.json。依赖 Python 3.10+、python-pptx、Pillow、PyMuPDF 和 LibreOffice 或 PowerPoint。

```sh
set -- --spec /app/work/plan.json --case /input/case.json --source "$P" --template "$T" --out /app/output
python scripts/deliver.py build "$@"
python scripts/deliver.py verify "$@"
```

3. 首轮 verify 用 LibreOffice 导出，已有同版原生 PDF 时加 --pdf 路径。首次导出后保留 partial 并产生 review-template.json。比对实际 PNG、PDF、原图和讲稿，复制此文件到 /app/work/review.json，在每页 observation 记录可见事实与问题，将剩余问题填入 unresolved，保持摘要值不变。再执行 `python scripts/deliver.py verify "$@" --pdf /app/output/presentation.pdf --review /app/work/review.json`。其他文件名按 deck_name 替换。检查 proof.json、result.json 的 exceptions，未映射的工单字段需基于真实证据在计划 fields 补齐。超出模板能力的内容应留在限制说明里。

## 在原稿上定点修订

当工单要求在已有 PPTX 内精确改字时，全局设 mode 为 edit，build 和 verify 都追加 --original 起始稿.pptx。逐页保留原版式序号、成稿目标文字和实际来源。只在授权页填 edits，每项写 shape_id、before、after、reason。备注对象另指定 part 为 notes。不修改的页省略 edits。形状 ID 来自起始稿，文字必须在该对象内唯一匹配，前后文、其他形状、母版、未改页和媒体保持原状。原稿需与指定模板同源，改页数、重建图表或换母版需单独迁移。跨行、域、链接和签名冲突应转人工处理。输出后检查 build.json 的 original_parts 和 result.json 的 change_record，再完成逐页复核。

三页合成稿只替换第 1 页标题。重新导出后第 2、3 页的 PNG 逐字节一致，PPTX 内部另外 51 个部件未改变。

以下为原稿局部修订的示例片段。合并到对应页的计划中，并同步把该页 title 改为目标文字。

```json
{
  "edits": [
    {
      "shape_id": 2,
      "before": "Two paths, one file",
      "after": "One file, two review paths",
      "reason": "Lead with the shared input"
    }
  ]
}
```
