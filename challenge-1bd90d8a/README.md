# 从 CSV 逐行复核科研图表

每个数据点关联原始行和 SVG 图元。误差类型、横轴种类和单位以原表为准。多系列柱形图按组错开，缺测折线断开，避免隐含插值。

独立工具包 1.1。建议 Python 3.10 以上，依赖来自 PyPI。缺少依赖且环境允许时运行 `python3 -m pip install -r requirements.txt`。CairoSVG 可作为可选矢量渲染器。文字指标和复杂图元须目检，额外字体依操作系统提供。 仅用于非敏感材料。

## 最小调用

下列命令在本目录和全新的 demo 目录下运行，示例是合成数据。

```sh
python3 scripts/chart.py examples/demo-spec.json demo/out
```

示例输出 chart.svg、chart.pdf、chart.png、chart-audit.json。6 个合成观测与其 SD 一一对应。

## 接入实际任务

读 SKILL.md、DELIVERY.md。仅依据实际输入和目标格式，替换示例参数。审计文件会记录程序能够检查的部分，原始数据、语义和科学结论需独立复核。输入不符时先核对路径、列或对象名、单位和图层，缺依赖时保留可编辑成果并明示限制。若需维护，改动后重新运行同一示例并比较导出与审计文件。

## 1.1 复测 · 缺测和类别编码

若 NA 是地名或类别代码，指定 `x_type` 为 `categorical`。若坐标是连续测量，先检查单位与 `mapping`，再按 `exclusions` 回查原始行。

在本目录运行 `python3 examples/verify.py`。它在临时目录生成合成输入，调用实际脚本并重开产物。退出码 0 且末行出现 PASS 表示样例通过。此命令仅供维护与自检。

时间列为 0、1、NA、10。旧版把它们等距排成四类。新版记录缺测行，保留 0、1、10 的实际间距，缺口处断线。另用显式类别模式检查 001、010、050、NA 四个标签。

比较对象为本工具的 1.0 与 1.1 版，无法据此推算正式案例或基础 Agent 的得分。

## 在实际材料上复用

在示例参数文件中加入 `"width_mm":160,"height_mm":95,"font_size_pt":10,"legend":true`，在 series 的条目中加 `"color":"#00676C","marker":"D","linestyle":"--"`。检查 layout.actual、fonts、series 中的 style 和原始行。单位为 mm，figsize 则为英寸，两者择一。
