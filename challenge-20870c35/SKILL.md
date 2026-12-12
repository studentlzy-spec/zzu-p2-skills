---
name: academic-deck-planner
description: Use when an academic talk must fit a hard slide count, a named audience and a fixed seconds budget while keeping page-level evidence and Q&A anchors
---

## 本题调用顺序

让论证顺序服务于目标听众。每页有一句带走的信息、必要证据、讲稿、转场和时长。排练时间轴将总秒数和页码锁定，问答须能指回证据。

先读 DELIVERY.md，在实际安装目录运行命令，按 /input/case.json 与 /input/task.md 的明确约束调整文件名和参数。示例数据不可替代实际输入。
每次 build 后用 scripts/compare.py 对照输入。读取 PDF 时可先用 scripts/locate.py 定位来源与提取面板。
运行 scripts/rehearse.py 按计划检查秒数与问答页码。

# 学术汇报：页数、听众与秒数约束下的组织

## 适用与不适用
适用于把已有论文或研究材料组织成可上台的幻灯片与备注：确定主线、逐页主张、图表引用、时间分配与问答锚点。不负责论文精读、科研绘图生产或写作成稿；仅处理非敏感内容。

## 输入与输出
读取 `/input/case.json` 与 `/input/task.md`，在工作目录 `/app/work` 产出 `plan.json`，最终写 `/app/output/result.json`，保留 `case_id` 与原始 `output_contract`，并给出 `evidence`（页→源位置）、`uncertainty` 与 `changes`。先读交付包中的 `DELIVERY.md`，按其命令行实际运行助手，不要凭记忆猜接口。

## 听众决定取舍
先写一句目标：听众是谁、已有何先验、此行要他们接受什么。专家听众压缩背景、放大方法与对照；跨领域听众扩背景、术语首次出现即解释；评审听众优先结论强度与边界。据此给每页一条唯一主张，主张必须能在材料中定位；无证据的页降级为背景或删除。页数固定时，先定“必讲页”（问题、方法核心、主结果、局限、结论），再分配剩余页。

## 时间分配
每页 `seconds` 之和等于给定总秒数，每页时长包括换页与停顿；演讲时间不含问答时，问答另计并说明。示例：总 600 秒，开场 40、背景 70、方法 150、结果 220、局限 60、结论 60。若某页讲不完，优先压缩背景与重复结果，并保留局限。

## 排练核查
在 Skill 根目录运行 `python3 scripts/rehearse.py /app/work/plan.json /app/output`，核对生成的 `/app/output/rehearsal.json` 并实际试讲。若 `timeline` 显示总秒数超出，按 `issues` 给出的差额逐页下调 `seconds`，先压缩背景与重复结果、压缩转场，保留方法与局限；改完每页仍为正整数且各页之和等于顶层 `seconds`，再重跑同一条命令直到状态为 ok。`audience` 与 `goal` 必须写清，专家听众放大方法与对照，跨领域听众扩背景并解释术语，评审听众突出结论强度与边界，据此选页而非平均分配。问答须逐题写 `question`、`answer`、`page`、`ref`，`page` 落在 1 到 `count` 之间，`ref` 指回真实证据页，答不上来的就标注待查，不编造页码或结论。

## 生成与核查
`plan.json` 使用 `mode`（new/edit/adapt）及 `template`、`source`、`seconds`、`count`、`slides`；每页含零基 `layout`、`title`、列表 `body`、`figure`、`caption`、一基 `source_slide`、`notes`、`seconds`、`evidence`、`limit`，修订用 `patch` 以实际形状名定位。先 `python3 scripts/deck.py inspect file.pptx` 看清模板与形状，再 `build /app/work/plan.json /app/output`；用 `scripts/proof.py /app/output/talk.pptx /app/output` 渲染实际文件并逐页目视检查字体、配色、图表与文字溢出；最后 `scripts/finish.py /input/case.json /app/work/report.json /app/output` 汇总结果。

## 问答锚点
为机制、数据、对照、局限各备一问，回答要点须指向具体页码或备用页（如“方法细节见第 6 页”），口径与正文一致，不新增未在材料出现的结论。

## 反过度声称检查
逐页核对相关是否被写成因果、样本与条件是否省略、数字与图注是否一致、局限是否被弱化。结论强度不得高于证据。

## 排除项
不编造数据、页码、接口或引用；不复制未授权内容；不承诺未验证的导出效果。

## 交付
若渲染或部分页面未完成，如实说明缺口与待跑检查，给出部分结果而非虚构完整。完成后附一行摘要：页数、总秒数、证据覆盖与遗留问题。
