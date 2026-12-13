---
name: paper-to-talk
description: 把完整论文和指定母版变成有页级证据、讲者备注、可编辑 PPTX 与实物预览的学术报告。Use for paper-to-slides, source figure selection and audience-specific talks with fixed time, layout and slide count.
---

# 论文转学术 PPT

[公开源码与调用例](https://github.com/studentlzy-spec/zzu-p2-skills/tree/main/round4/ppt-c7b80f0d) · 3.0 · 提交版在根目录 GITHUB_URL.txt 固定到具体提交。无需联网。

## 先读原始任务，尽快落盘

你负责论文判读、证据取舍和演讲，脚本只完成定位、构建、渲染和核对。在官方环境先执行

```sh
S=/skills/weekly-skill
mkdir -p /app/work /app/output
cat /input/case.json /input/task.md
find /input -type f
```

打开实际工单、模板、初始稿和所有相关材料，路径由案例决定。记录听众、语言、时长、要求的总页数或上限、是否包含封面与备份、必须与禁止的内容、版式、字体和交付文件名。把每项约束写成可以在成品上回答的问题。优先服从工单和原始 output_contract 的结构与类型。示例仅演示接口。

```sh
python3 -B /skills/weekly-skill/scripts/paper.py read /input/实际论文.pdf
python3 -B /skills/weekly-skill/scripts/deck.py inspect /input/实际模板.pptx > /app/work/layout.json
```

按物理页通读 work/paper.txt、摘要、正文、方法、结果、讨论、全部相关图注和补充说明。查看 pages-index.json 中的低文本页，打开对应 PDF 原页复核段落顺序、栏、公式、图号和坐标。必要时只对扫描页 OCR 并看原件。不要从文件名、领域标签或摘要推断整篇内容。没有 PDF 就用真实材料的章节、表行或记录号，在 evidence 标明，省去 paper 字段。

## 围绕听众必须理解的一个问题编排

先写一句可证伪的主结论及适用条件，列出支持它所需的最少证据和一个最重要限制，再向前补充问题与关键方法。每页标题表达一个有范围的主张，正文说明比较对象和依据。把不影响判断的技术细节移到备注。按听众已有知识分配铺垫时间，结果页留出看坐标和读数量级的时间。各页 seconds 实际求和。不得用空白页满足总数，也不要删掉限制来压缩页数。

| 页面任务 | 要确认的问题 |
|---|---|
| 引入和方法 | 现有方法缺口是什么，设计、对照、评价单位和适用人群是什么 |
| 关键证据 | 哪个图的哪个面板支持本页，基线、数值、方向、单位、样本量、误差含义与条件是否齐全 |
| 收束 | 本文结果允许说到哪里，哪些只是背景、作者推测或自己的建议，还有什么反例或不确定性 |

区分本文结果、他人引文、机制示意和模拟。关联不改写成因果，未检出不等于不存在。每个结果页在图旁放可见的原始编号、面板号、页码及必要条件，保留图例、误差定义和坐标轴。截取必须依据实际页图，先看裁图再确认。若表格需要编辑，建立原生表格并核对单元格，不能整页截图。每页 notes 用口语说明如何读图、要强调哪个比较、被追问时的证据与限制。transition 自然引出下一页，不要逐行重复正文。必要时备注中列出问答与出处。

## 从一份计划生成可编辑文件

在 /app/work/plan.json 写入实际数据。模板用绝对路径。先按 layout.json 选从 0 开始的 layout 和原始占位符 idx。用真实母版、页脚和主题，遵守安全区，双栏优先选已有双栏槽位。表意图与数据图写明各自性质。以下只说明一条计划记录的形状，不能直接当答案。

```json
{"mode":"new","paper":"/input/paper.pdf","template":"/input/template.pptx","audience":"组会","goal":"说明比较的边界","count":1,"seconds":30,"slides":[
 {"layout":1,"title":"条件限定的结论","body":["可在原文定位的主要数值和单位"],"role":"result","seconds":30,"notes":"解释图里的对照如何读","transition":"再看限制","limit":"具体外推边界","caption":"Fig. 1 · p. 2",
 "anchors":[{"page":2,"role":"result","quote":"short exact source phrase","figure_id":"Fig. 1","values":["8 min"],"basis":"说明该面板如何支持主张","clip":[55,144,556,367]}]}]}
```

- 每页至少一项 anchors，page 从 1 开始。quote 为该页短原文。图像型证据写 locator 和亲眼核实的 observation。values 写同页确实展示的原始数字和单位。需要换算或翻译时保留原始值、公式、显示值与原因。不能用备注或整个 PDF 其他页凑命中。
- clip 是原始 PDF 的点坐标，先核对范围。每页单个主裁图可直接嵌入，文字页省略 clip、figure_id 和 caption。多个子图、编辑原稿和特殊限制见 [详细交付说明](DELIVERY.md)。讲者备注不会占正文空间。
- 运行 `python3 -B /skills/weekly-skill/scripts/paper.py run /app/work/plan.json`。将先保存原生 talk.pptx，读取实际页面、备注和图片摘要，核对母版、页码和源句，调用 LibreOffice 导出 talk.pdf、各页 PNG 及 result.json。案例要求不同路径或格式时同步调整产物与映射。额外必填字段按真实结果在 contract_values 补充。

## 必须看实际投影效果

打开 output/pages.json、comparison.json、render-audit.json 及所有 page-*.png。逐页检查标题是否溢出、图号与面板位置、图例最小字、公式符号、页眉页脚、颜色和图像比例。回读备注，试讲过渡。文句命中、图像哈希或打开文件均不能替代科学判断。检查反例和遗漏，把 work/review-template.json 复制为 work/review.json。保留各项摘要与顺序，按页填写 layout（实看排版与图例的观察）、evidence（主张及原文定位的复核结论），把待修问题写入 unresolved 数组。使用同一计划执行 paper.py verify，已有同版导出时追加 --pdf /app/output/talk.pdf。修订计划必须重新 run。

最终目录 /app/output 保留实际 PPTX、页级证据、真实预览与 result.json 中原 case_id 和所有约定字段。缺原件、缺证据、软件故障分别报告，保留已完成部分与未满足的约束。检查文件名和备注实际在 PPTX 内，勿交示意结果或猜测的得分。

## 两步验收
首次 run 或带同版 PDF 的 verify 会先落盘 PPTX、导出件和 work/review-template.json。尚未逐页核查时返回 1 和 partial，先读取所有问题，再打开各页 PNG 与论文对应位置。完整填写模板副本 work/review.json，每个页面分别记录 layout 和 evidence。未解决问题写入 unresolved，确无问题才写空数组。不得用复制的通过标记代替目检。
再次执行 verify，指定 --pdf /app/output/talk.pdf 复用刚核对的同版 PDF。检查 review-audit.json 与 result.json。稿件、PDF 或任一预览变化需重审。构建非零先查 deck-audit.json，修订再重建，旧稿可打开也不能作完成依据。
