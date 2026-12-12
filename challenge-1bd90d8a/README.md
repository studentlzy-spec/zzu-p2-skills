# 从 CSV 逐行复核科研图表

每个数据点关联原始行和 SVG 图元。误差类型、横轴种类和单位以原表为准。多系列柱形图按组错开，缺测折线断开，避免隐含插值。

独立工具包 1.0。建议 Python 3.10 以上，依赖来自 PyPI。缺少依赖且环境允许时运行 `python3 -m pip install -r requirements.txt`。CairoSVG 可作为可选矢量渲染器。文字指标和复杂图元须目检，额外字体依操作系统提供。 仅用于非敏感材料。

## 最小调用

下列命令在本目录和全新的 demo 目录下运行，示例是合成数据。

```sh
python3 scripts/chart.py examples/demo-spec.json demo/out
```

示例输出 chart.svg、chart.pdf、chart.png、chart-audit.json。6 个合成观测与其 SD 一一对应。

## 接入实际任务

读 SKILL.md、DELIVERY.md。仅依据实际输入和目标格式，替换示例参数。审计文件会记录程序能够检查的部分，原始数据、语义和科学结论需独立复核。输入不符时先核对路径、列或对象名、单位和图层，缺依赖时保留可编辑成果并明示限制。若需维护，改动后重新运行同一示例并比较导出与审计文件。
