# 科研示意图的连线与源图校对

图元之间的方向、空间顺序和尺度要分别验证。材料没有给出尺寸时，写清非按比例绘制。对每条边记录端点、线型、依据和实际路径。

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

## 1.1 复测 · 连线文字和空间冲突

在边上填写 `label`，核对 `scene-audit.json` 的 `labels` 与路径，检查真实字体渲染。拥挤时移动节点或扩展画布，不擅自删减单位。

在本目录运行 `python3 examples/verify.py`。它在临时目录生成合成输入，调用实际脚本并重开产物。退出码 0 且末行出现 PASS 表示样例通过。此命令仅供维护与自检。

在两条往返连线上加入 Send 8 min 与 Return 6 min。旧版丢失两条标签。新版两条均保留为可编辑文本。把一条改成超长标签后，审计保留完整原文并标注空间不足。

比较对象为本工具的 1.0 与 1.1 版，无法据此推算正式案例或基础 Agent 的得分。

## 在实际材料上复用

运行 `python3 scripts/bindings.py demo/out/figure.svg demo/work/links.json demo/out/bindings.json`。若使用其他目录或文件名，改为实际路径。逐个源位置核对显示内容和直接属性。

## 原生矩形图复核
先运行 python3 examples/replay.py --work demo，得到独立临时子目录。示例运行新建、按 ID 修订、冻结源文件差分、二次导出和合成契约，检查缺来源、重复编辑 ID 与超长标签。目检另做。正式图执行 python3 scripts/routes.py scene.json figure.svg routes.json，使用实际路径。仅支持 scene.py 的本机坐标和端符约定，检查单个可见线段与矩形内部相交，无法排除虚线空隙、圆角、字体和标签重叠问题。保留渲染预览复核。
