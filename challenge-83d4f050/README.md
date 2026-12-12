# 已给定概念图的版式与导出检查

只对有明确来源、已给定内容的非敏感概念图做版式检查与可逆修订。保留原图的图层、文字、线型、图例和位置记录。不得设计或推导生物过程，不处理实验操作、病原、毒素或高风险材料。

独立工具包 1.1。建议 Python 3.10 以上，依赖来自 PyPI。缺少依赖且环境允许时运行 `python3 -m pip install -r requirements.txt`。CairoSVG 可作为可选矢量渲染器。文字指标和复杂图元须目检，额外字体依操作系统提供。 仅用于非敏感材料。

## 最小调用

下列命令在本目录和全新的 demo 目录下运行，示例是合成数据。

```sh
python3 scripts/scene.py examples/scene.json demo/work
python3 scripts/deliver.py demo/work/scene.svg demo/out --stem figure --dpi 150
```

示例的两条反向连线从中部矩形的上下两边绕过。示例输出包括 figure.svg、figure.png、figure.pdf 和 figure.audit.json。

## 接入实际任务

读 SKILL.md、DELIVERY.md。仅依据实际输入和目标格式，替换示例参数。审计文件会记录程序能够检查的部分，原始数据、语义和科学结论需独立复核。输入不符时先核对路径、列或对象名、单位和图层，缺依赖时保留可编辑成果并明示限制。若需维护，改动后重新运行同一示例并比较导出与审计文件。

## 1.1 复测 · 本地 SVG 引用与可逆编辑

查看审计的 `references.items`，核实相关图元在源文件中存在且唯一。`changes` 可用于追溯。复杂 CSS、渲染器差异和语义正确性仍要人工检查。

在本目录运行 `python3 examples/verify.py`。它在临时目录生成合成输入，调用实际脚本并重开产物。退出码 0 且末行出现 PASS 表示样例通过。此命令仅供维护与自检。

在办公流程源图中加入不存在的填充引用 `url(#gone)`。旧版未标记引用缺失，新版记录引用图元、属性与目标。另把 Review A 改为 Review B，变更记录保留修改前后的文字。

比较对象为本工具的 1.0 与 1.1 版，无法据此推算正式案例或基础 Agent 的得分。

## 在实际材料上复用

运行 `python3 scripts/bindings.py demo/out/figure.svg demo/work/links.json demo/out/bindings.json`。若使用其他目录或文件名，改为实际路径。逐个源位置核对显示内容和直接属性。
