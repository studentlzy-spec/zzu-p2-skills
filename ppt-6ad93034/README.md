# 保留原始对象的演示文稿修订

只改已指定的文字和备注，跟踪原稿中保留的图片、图表与对象标识。脚本不自动改写复杂富文本或重建原生图表，需按任务采用保留格式的局部编辑并记录差异。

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

## 1.1 复测 · 只改选定文字

从 `inspect` 的 objects 读取整数 ID。要保留分段格式时，在相应页的 `replacements` 逐条指定 `shape_id`、`before` 与 `after`，再对照 `comparison.json`。跨格式段或多处同名匹配先由人核定。

在本目录运行 `python3 examples/verify.py`。它在临时目录生成合成输入，调用实际脚本并重开产物。退出码 0 且末行出现 PASS 表示样例通过。此命令仅供维护与自检。

给同一段设置三段不同格式的文字，只把加粗的 8 minutes 改为 6 minutes。旧版忽略局部修改。新版修改了目标文字，另两段、粗体、页面备注和源文件均保持原样。改动额外标题会被独立比较器发现。

比较对象为本工具的 1.0 与 1.1 版，无法据此推算正式案例或基础 Agent 的得分。

## 在实际材料上复用

按修订范围选择整框 patch 或单格式段 replacements。`pages.py` 输出页码、形状、原始证据和改动记录，便于从指定对象核对未要求修改的相邻文字。
