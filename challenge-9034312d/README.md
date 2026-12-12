# 实验装置与技术路线图的连接审查

按图核对每个端口的入线、出线与终点，区分逻辑依赖和实体连线。若同类部件有多个，逐个编号。源图优先，局部修改要有前后对照。

独立工具包 1.0。建议 Python 3.10 以上，依赖来自 PyPI。缺少依赖且环境允许时运行 `python3 -m pip install -r requirements.txt`。CairoSVG 可作为可选矢量渲染器。文字指标和复杂图元须目检，额外字体依操作系统提供。 仅用于非敏感材料。

## 最小调用

下列命令在本目录和全新的 demo 目录下运行，示例是合成数据。

```sh
python3 scripts/scene.py examples/scene.json demo/work
python3 scripts/deliver.py demo/work/scene.svg demo/out --stem figure --dpi 150
```

示例的两条反向连线从中部矩形的上下两边绕过。示例输出包括 figure.svg、figure.png、figure.pdf 和 figure.audit.json。

## 接入实际任务

读 SKILL.md、DELIVERY.md。仅依据实际输入和目标格式，替换示例参数。审计文件会记录程序能够检查的部分，原始数据、语义和科学结论需独立复核。输入不符时先核对路径、列或对象名、单位和图层，缺依赖时保留可编辑成果并明示限制。若需维护，改动后重新运行同一示例并比较导出与审计文件。
