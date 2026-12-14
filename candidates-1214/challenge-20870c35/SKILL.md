---
name: evidence-based-report-organization
description: Organize given research material into a purpose-built academic talk - fix the report goal, audience, duration and slide budget, then lay out a claim-per-page narrative order with an evidence anchor and a confidence label per page, plus a Q&A backup plan. Use for "学术汇报内容组织" / report content organization tasks where the work is choosing what goes on each page, in what order, and how strongly to state it - not writing the science. Do not use for paper close-reading, prose polishing or drawing figures.
---

# Evidence-based report organization

[GitHub 公开作品](https://github.com/studentlzy-spec/zzu-p2-skills/tree/main/candidates-1214/challenge-20870c35) · 交付包内 GITHUB_URL.txt 指向本次固定版本。来源与改动见 ORIGIN.md。

## 在原稿上定点修订

当工单要求在已有 PPTX 内精确改字时，全局设 mode 为 edit，build 和 verify 都追加 --original 起始稿.pptx。逐页保留原版式序号、成稿目标文字和实际来源。只在授权页填 edits，每项写 shape_id、before、after、reason。备注对象另指定 part 为 notes。不修改的页省略 edits。形状 ID 来自起始稿，文字必须在该对象内唯一匹配，前后文、其他形状、母版、未改页和媒体保持原状。原稿需与指定模板同源，改页数、重建图表或换母版需单独迁移。跨行、域、链接和签名冲突应转人工处理。输出后检查 build.json 的 original_parts 和 result.json 的 change_record，再完成逐页复核。

## 本次修订的用法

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


Given already-produced research material, decide *what goes on each page, in
what order, and how strongly to claim it*, for a **specific** goal, audience and
time box. This package is about organization and traceability, not authorship.

## When to use
- The task says 学术汇报内容组织 / organize a talk / audience-and-time slide plan.
- You have source material (paper, results, prior slides) and a report purpose
  (group meeting, defense, review) with an audience and a time/slide budget.
- Output must be a page-ordered outline + evidence map + Q&A prep, buildable
  into an editable deck with real speaker notes.

Do not use for: literature review writing, generating new results, figure design.

## Runtime
Set `SKILL_DIR` to the directory containing this SKILL.md, normally
/skills/weekly-skill. Use python3; build and stage under /app/work and
write the requested files into /app/output. Read both task.md and case.json.
Copy all requested field names into /app/output/result.json, placing verified
case values in the fields and reporting missing evidence as partial.

## Read the actual environment first
```
python3 "$SKILL_DIR/scripts/ppt_kit.py" inspect /input/<template>.pptx
```
Read `/input/case.json` and `task.md` for the **fixed** audience, duration and
slide count. Use those verbatim; do not loosen them.

## Workflow
1. **Goal -> checkable target.** Turn "what should this talk achieve" into a
   testable statement (e.g. "reviewers accept the method is novel") and derive
   page count / time / claim strength from it.
2. **Audience model.** Note prior knowledge, concerns and likely challenges;
   this sets how much background and evidence depth each page carries.
3. **Narrative order.** On the problem->method->results->conclusion spine,
   choose a path with a hook and a deliberate build-up - not the paper's table
   of contents.
4. **Per-page emphasis.** One claim per page + supporting evidence + a confidence
   label (primary / control / background / limitation). Compress paragraphs to
   one speakable sentence.
5. **Q&A prep.** Pre-empt questions on mechanism, data, controls and limitations;
   attach a backup slide / reference per anticipated question.
6. **Validate + build.**
   ```
   python3 "$SKILL_DIR/scripts/ppt_kit.py" check-plan       fixtures/org_plan.json
   python3 "$SKILL_DIR/scripts/ppt_kit.py" check-evidence   fixtures/evidence_map.json
   python3 "$SKILL_DIR/scripts/ppt_kit.py" build --template <tpl> --spec <spec> --out deck.pptx
   ```
   `check-plan` enforces that the audience/duration/slide budget exist and that
   the page list does not exceed the declared budget.

## Output contract
Keep the case's own `output_contract` keys. Minimum honest payload in
`/app/output`:
- `org_plan.json` (goal, audience, duration, slide budget, page order, Q&A)
- `evidence_map.json` (page -> claim -> source -> strength)
- editable `deck.pptx` + PDF/PNG preview with native notes
- `result.json` with `case_id`, status, sources, uncertainty, change records.

## Inputs / outputs
- In: source material, fixed audience/time/count, template, `/input/case.json`.
- Out: org plan, evidence map, deck + preview, `result.json`.

## Limitations (honest)
- Confidence labels are the author's judgement and must cite where they come from.
- Overflow is an estimate; confirm on a real render.
- No fabricated citations, data or answers; missing material is reported as such.
