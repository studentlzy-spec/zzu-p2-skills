# 基于真实母版的演示文稿迁移

从真实模板开始，按源页和目标页建立对应。检查布局、母版、主题、信息丢失和缺省占位符。复杂图表应保留编辑对象，不能以整页截图代替。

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

## 1.1 复测 · 核对模板中的原图

先通过 `inspect` 选择本页原图的整数 `source_picture_id`。对照 `comparison.json` 检查目标母版、主题、画布和图片摘要。图像裁切、旋转、组合和原生图表需另行核对。

在本目录运行 `python3 examples/verify.py`。它在临时目录生成合成输入，调用实际脚本并重开产物。退出码 0 且末行出现 PASS 表示样例通过。此命令仅供维护与自检。

用一页源稿和目标模板，选择源页唯一图片的 ID。旧版迁移后图片数量从 1 变成 0。新版保留这一张图片，重开后的字节与源图一致，布局链接指向指定模板。再换入同数量的另一张图，比较器会指出原图 ID 和源页。

比较对象为本工具的 1.0 与 1.1 版，无法据此推算正式案例或基础 Agent 的得分。

## 在实际材料上复用

`inspect` 会列出各组 master_index 和组内 layout。模板适配支持按 source_chart_id 迁移带独立工作簿的原生图表。用 `pages.py` 的 title_boxes_pt_by_layout 查同版式离群页，用 `comparison.json` 定位漏掉的源对象。
