# SUBMISSION - ppt-c7b80f0d (论文转学术 PPT / paper-to-deck)

提交包只含文本文件；不包含 pdf/docx/pptx 等二进制文档，不含账号凭证或 API Key。
本作品对应公开题 `ppt-c7b80f0d`。

## 好任务
论文是连续叙述，学术报告是页级离散表达。真实痛点是：Agent 常把摘要和正文
按段落贴进页面，主线丢失、图号与正文引用错位、示意图被当实验数据、模板被覆盖。
本题要求把固定论文转成"主线成立、页序可讲、每页可回溯到论文图表、可在指定模板
中打开编辑"的学术 PPT，因此值得做成可复核、可复跑的 Skill，而不是一次性排版。

## 好作品
`SKILL.md` 定义"读真实输入 -> 抽主线 -> 页级主张 -> 证据映射 -> 用真实母版/版式
构建 -> 写原生备注 -> 渲染自查"的链路，只负责"论文内容如何变成可讲、可核验、
可编辑的 PPT"。共享 `scripts/ppt_kit.py`（python-pptx）按占位符**类型**而非标签
选版式，写入真实 notesSlide，图片按容器等比 contain，并提供 `inspect`、
`check-evidence`、`diff`、`preservation` 等自查命令。输入为 `/input/case.json` +
`task.md` + 论文/材料 + 模板；输出为可编辑 pptx、PDF/PNG 预览、页级证据映射与
`result.json`（保留原 `output_contract` 字段与 `case_id`）。
适用条件：输入已给定论文与模板；不适用：论文精读成稿、科研绘图美化、写作润色。

## 好效果

随包的合成案例提供三组第 7 天的原始计数。逐页核对时，可从同一张表复算百分比、
百分点差与双侧 Fisher 检验，并追踪到页级主张。脚本检查缺少证据锚点的页面。

本地回归使用带有示例页的自定义尺寸模板，验证生成的页数、实际母版版式、
原生可编辑讲者备注和数值。PowerPoint 原生预览用于检查页面内容是否确实渲染。
这些检查是合成材料上的技术验收。对基础 Agent 的质量和效率增益由官方案例统一评估。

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

在原稿上定点修订。三页合成稿只替换第 1 页标题。重新导出后第 2、3 页的 PNG 逐字节一致，PPTX 内部另外 51 个部件未改变。
