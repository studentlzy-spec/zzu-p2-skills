# 突出主结果的单页图形摘要

只对同一单位、同一口径、非负且有真实零点的成对数值使用双条图。其他材料按原文编排单页可编辑图，区分研究问题、方法、主要证据、结论和边界。

独立工具包 1.1。建议 Python 3.10 以上，依赖来自 PyPI。缺少依赖且环境允许时运行 `python3 -m pip install -r requirements.txt`。CairoSVG 可作为可选矢量渲染器。文字指标和复杂图元须目检，额外字体依操作系统提供。 仅用于非敏感材料。

## 最小调用

下列命令在本目录和全新的 demo 目录下运行，示例是合成数据。

```sh
python3 scripts/summary.py examples/summary.json demo/work
python3 scripts/deliver.py demo/work/summary.svg demo/out --stem figure --dpi 150
```

示例输出 figure.svg、figure.png、figure.pdf 和 figure.audit.json。演示资料只有两次记录，图中保留这个限制。

## 接入实际任务

读 SKILL.md、DELIVERY.md。仅依据实际输入和目标格式，替换示例参数。审计文件会记录程序能够检查的部分，原始数据、语义和科学结论需独立复核。输入不符时先核对路径、列或对象名、单位和图层，缺依赖时保留可编辑成果并明示限制。若需维护，改动后重新运行同一示例并比较导出与审计文件。

## 1.1 复测 · 核对有方向的差值

给 `comparison` 写明运算、差值、同一单位和出处。对照 `summary-audit.json` 的 stated 与 computed。只有该结构化差值可自动检查，标题、正文和因果解释要单独复核。

在本目录运行 `python3 examples/verify.py`。它在临时目录生成合成输入，调用实际脚本并重开产物。退出码 0 且末行出现 PASS 表示样例通过。此命令仅供维护与自检。

两次记录分别为 8 分钟与 6 分钟。旧版忽略结构化差值中的符号错误。新版将第 2 行减第 1 行，拒绝 +2，接受 −2 并保留可编辑标记。缺少行来源时停止标注差值。

比较对象为本工具的 1.0 与 1.1 版，无法据此推算正式案例或基础 Agent 的得分。

## 在实际材料上复用

多面板示例用 `python3 scripts/panels.py examples/panels.json demo/panels` 和 `python3 scripts/deliver.py demo/panels/panels.svg demo/export --dpi 150`。示例只含两次独立计时，不声明因果。
