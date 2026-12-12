# 从论文原页到可讲的演示文稿

完整阅读源文，逐页关联论点、图表编号、单位和页码。核对图注后裁切必要的面板。导出件里的图号和讲稿可回到原文，避免把背景引文当成本研究的发现。

独立工具包 1.1。建议 Python 3.10 以上，依赖来自 PyPI。缺少依赖且环境允许时运行 `python3 -m pip install -r requirements.txt`。幻灯片渲染需可执行的 LibreOffice，或从同一文件实际导出的 PDF。 仅用于非敏感材料。

## 最小调用

下列命令在本目录和全新的 demo 目录下运行，示例是合成数据。

```sh
python3 scripts/deck.py build examples/plan.json demo/out
python3 scripts/compare.py examples/plan.json demo/out
python3 scripts/proof.py demo/out/talk.pptx demo/out
```

示例从无模板的合成计划生成两页 talk.pptx 和审计记录。真实渲染成功后得到 talk.pdf 和逐页 PNG。

## 接入实际任务

读 SKILL.md、DELIVERY.md。仅依据实际输入和目标格式，替换示例参数。审计文件会记录程序能够检查的部分，原始数据、语义和科学结论需独立复核。输入不符时先核对路径、列或对象名、单位和图层，缺依赖时保留可编辑成果并明示限制。若需维护，改动后重新运行同一示例并比较导出与审计文件。

## 1.1 复测 · 从原页到成稿核对证据

将 `source-audit.json` 的有效面板路径写入 `figure`，复制 `image_sha256`，运行 `compare.py`。唯一文字命中和非单色裁图都不能证明图文对应，需回原页确认标尺、图例和结论。

在本目录运行 `python3 examples/verify.py`。它在临时目录生成合成输入，调用实际脚本并重开产物。退出码 0 且末行出现 PASS 表示样例通过。此命令仅供维护与自检。

同页同一段图注，分别用空白区域、有内容区域和错误引文测试。旧版接受空白图。新版仅导出有内容且引文唯一的面板，重开 PPTX 可验证嵌图的摘要。用另一份摘要核对会报告差异。

比较对象为本工具的 1.0 与 1.1 版，无法据此推算正式案例或基础 Agent 的得分。

## 在实际材料上复用

先从 ledger 的页码和短句定位原文，再把图像摘要随计划交付。`pages.py` 的 source_to_pages 与 pages 可沿两个方向核对页码、主张和出处。
