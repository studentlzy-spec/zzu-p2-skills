---
name: graphical-abstract-editorial
description: Use when composing or repairing a one-page graphical abstract whose single measured result must dominate while question method boundary and legend stay legible
---

## 本题调用顺序

只对同一单位、同一口径、非负且有真实零点的成对数值使用双条图。其他材料按原文编排单页可编辑图，区分研究问题、方法、主要证据、结论和边界。

先读 DELIVERY.md，在实际安装目录运行命令，按 /input/case.json 与 /input/task.md 的明确约束调整文件名和参数。示例数据不可替代实际输入。
只有满足条件的数值对照才调用 scripts/summary.py。无定量结果时，改为以有证据的主要发现为视觉中心。

## 双条图适用与核查

仅当输入恰有同一单位、同一度量、共享真实零点且非负的两条来源明确数值时，才用 summary.py。在 /skills/weekly-skill 中按 examples/summary.json 填写真实输入，再运行 `python3 scripts/summary.py /app/work/summary.json /app/work/draft`；核对 `summary-audit.json` 的 status 与 sha256，并复算 claim 的差值。若输入不是成对数值——例如多面板或多项指标——不要强塞成两条：先逐项检查各面板的度量、单位与来源是否独立，删除无来源数字，把不支持因果或机制的表述降级为“相关”或标“假设”；多面板时改用原生 SVG 分面板编排，主结果仍居中心。

# 单页图形摘要的编辑设计

## 适用与目标
输入为 `/input/case.json` 与 `/input/task.md`。先读任务与材料，抽取研究问题、方法、边界条件、核心测量结果及来源位置；再在 `/app/work` 内从零建立原生可编辑 SVG（真实 `<text>`、分组与稳定 `id`），或基于实际源文件编辑。禁止只交位图。

## 版式与语义规则
- 视觉中心只放一个核心测量结果，占版面约 40%–55%，用最大字号与最强对比；其余元素服从它。
- 研究问题置于顶部一行；方法与样本流用横向窄带表示；边界（范围、条件、未覆盖项）紧邻方法，用短句明示。
- 结果旁放微图（microplot）或来源小插图，标出数据文件与行号；图例紧凑靠底，单位、n、误差含义齐全。
- 箭头只用于材料中已证明的方向或流程。相关性写作“相关/伴随”，不得写成“导致/驱动”；机制假设须标“假设”。
- 色彩编码与图例一一对应，并做灰度检查；文字不小于 8 pt 当量，避免溢出画布。

## 交付流程
1. 阅读 `DELIVERY.md`，按其约定执行，不依赖其他辅助脚本名。
2. 在 /app/work 生成或修改 `input.svg`，逐元素保留 ID 便于回改。
3. 运行 `python3 scripts/deliver.py /app/work/input.svg /app/output --stem figure --dpi 300`；如需微调，追加 `--edits edits.json`，其内容为 `{id, text}` 或 `{id, attrs}` 的列表。
4. 运行 `scripts/finish.py /input/case.json /app/work/report.json /app/output` 写出 `/app/output/result.json`，包含 `case_id`、沿用输入 `output_contract`，并列出 `evidence`（元素到来源的映射）、`uncertainty` 与 `changes`。
5. 实际打开导出图逐项目检后再结束。

## 缩略图阅读测试
将成图缩到约 320 px 宽或后退至手臂距离，限时 5 秒，回答三点：最重要数字是什么、研究问题是什么、方法边界是否可见。任一项失败即修正：放大或前移主结果、删减装饰、合并图例、提高对比度，然后重测。至少记录一次测试与对应改动。

## 诚实汇报
若某要素缺来源、导出异常或测试未过，在 `result.json` 与说明中明确标为部分完成及原因，不臆造数值或因果关系。
