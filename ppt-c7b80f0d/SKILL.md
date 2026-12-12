---
name: paper-to-talk
description: Use when turning a full paper into a talk by locating figure captions by page, cropping panels, and tracking figure IDs units and novel versus background claims
---

## 本题调用顺序

完整阅读源文，逐页关联论点、图表编号、单位和页码。核对图注后裁切必要的面板。导出件里的图号和讲稿可回到原文，避免把背景引文当成本研究的发现。

先读 DELIVERY.md，在实际安装目录运行命令，按 /input/case.json 与 /input/task.md 的明确约束调整文件名和参数。示例数据不可替代实际输入。
每次 build 后用 scripts/compare.py 对照输入。读取 PDF 时可先用 scripts/locate.py 定位来源与提取面板。

# 论文转学术汇报（paper-to-talk）

## 适用与边界
把一篇完整论文改写成页级可讲的学术汇报：一页一个主张，主张背后挂着论文中确切的图、表、章节或页码。不做论文结论生成、科研绘图美化或写作润色。示例一律用中性的日常办公素材。

## 固定运行环境
工作区为 /skills/weekly-skill 时：读 /input/case.json（案例说明与输出约束）与 /input/task.md；中间产物写 /app/work；结果写 /app/output/result.json，必须保留 case_id 与原始 output_contract 的字段，并附 evidence、uncertainty、changes。

## 先读文档，再动手
必须先通读 DELIVERY.md（详述构建 CLI、模板占位符与导出流程），再实际运行辅助脚本，不得凭猜测调用接口：
- python3 scripts/deck.py inspect file.pptx：查看布局、占位符与位置。
- python3 scripts/deck.py build /app/work/plan.json /app/output：生成演示文件。plan 含 mode（new/edit/adapt）、template、source、seconds、count、slides；每页含 layout（从 0 计）、title、body（列表）、figure、caption、source_slide（从 1 计）、notes、seconds、evidence（列表）、limit；patch 以真实形状名为键。
- python3 scripts/proof.py /app/output/talk.pptx /app/output：把实际生成的 deck 渲染成图。
- python3 scripts/finish.py /input/case.json /app/work/report.json /app/output：汇总为 result.json。

## 核心流程
1. 按页定位图注：在源 PDF 中逐页找到图号与图注原文并记页码，不靠记忆。
2. 裁切子图：多面板图按面板裁切，分别标注 (a)(b)，避免整图塞入导致看不清。
3. 建立台账：逐条登记 figure_id、面板、caption 摘要、source_slide、单位与量级，以及是本文结果还是引文背景。
4. 区分新颖与背景：只有本文贡献的数据作主结论证据；他人结果、示意图、示意曲线必须标为背景，不得当实验数据。
5. 选证据：优先为每页主张配 1 张直接支持它的图或表，宁少而准。
6. 写备注：notes 说明过渡、强调点与被追问时的补充证据，不重复页面文字。
7. 标不确定：caption 不清、单位缺失、面板对应存疑时写入 uncertainty 并给出处置，不臆测数值。

## 源 PDF 图注与主张绑定
在 Skill 目录运行 `python3 scripts/locate.py /input/source.pdf /app/work/ledger.json /app/work/bounds`。ledger 为数组，每行 `{"page":2,"quote":"图注中一段短原文","claim":"本页主张","target":"slide 2","clip":[50,80,370,310]}`；page 从 1 计，clip 以 PDF 点为单位、可省略。脚本输出 source-audit.json 与 panel-NN.png 及 image_sha256，并统计 quote 在页内的精确命中 text_hits。核对裁图保真：目视确认 panel-NN.png 仍保留坐标轴标尺、图注与 (a)(b) 分组，text_hits 须为 1，若为 0 或多处命中则回原页目检；文本命中只证明该句存在，不证明主张成立，仍须人工核对图注与结论是否对应。如需复核裁切边界，可打开 panel-NN.png 目视比对坐标与图注是否完整。

## 源台账（每页一行）
page | claim | source_slide | figure_id | caption摘要 | 单位 | novel/background | evidence | uncertainty

## 渲染与自检
每次 build 后运行 proof.py，逐页目视检查：文字是否溢出、字号是否被压小、图是否被拉伸、编号与正文是否对得上、页脚配色是否被模板覆盖。发现问题回到 plan 修正后重跑。

## 交付与交接
finish.py 汇总 result.json，确保 case_id、output_contract、evidence、uncertainty、changes 齐全，changes 记录相对模板或上版的每次修改。交接时提供 plan.json、生成的 pptx、渲染图与源台账，并说明未决项。若某步（PDF 加密、公式为图片、占位符不足等）无法完成，如实给出 partial，写明缺哪页、缺何证据与影响范围，不伪造完整内容。
