# 从论文原页到可讲的演示文稿

完整阅读源文，逐页关联论点、图表编号、单位和页码。核对图注后裁切必要的面板。导出件里的图号和讲稿可回到原文，避免把背景引文当成本研究的发现。

独立工具包 3.0。建议 Python 3.10 以上，依赖来自 PyPI。缺少依赖且环境允许时运行 `python3 -m pip install -r requirements.txt`。幻灯片渲染需可执行的 LibreOffice，或从同一文件实际导出的 PDF。 仅用于非敏感材料。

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

## 实际论文入口

在具有 PyMuPDF、python-pptx、Pillow 与 LibreOffice 的环境运行。素材路径相对于计划文件或使用绝对路径。仅清点与裁图使用真实材料。read 生成物理页索引与文本，不重建科学内容。运行示例中的论文、模板与工单请替换成实际文件。

```sh
python3 scripts/paper.py read ./input/paper.pdf --work ./work
python3 scripts/deck.py inspect ./input/template.pptx
python3 scripts/paper.py run ./work/plan.json --work ./work --case ./input/case.json --out ./out
```

没有 LibreOffice 时，用 build 代替 run，在 PowerPoint 中打开实际 out/talk.pptx 并导出 PDF。再用 verify 加同一组参数及 --pdf 实际路径。不要改动构建与核验之间的底稿、模板或原文。若使用其它文件名，先做完验证，再同步更新路径和 result.json。讲者备注单独记录聆听节奏，可用 transition、emphasis 和 qa。建议在工作区保存未修改的原文版本，根据来源使用许可处理图表。

输出包括可编辑演示、PDF、逐页 PNG、pages.json、comparison.json、deck-audit.json、render-audit.json 和 result.json。对纸面图像与投影的文字可读性、图注和坐标轴需实际看图。只从文字层无法判定科学结论。源码内 anchors.py 的核对仅覆盖显式申报的原文片段和值，数值换算、扫描内容、跨页表格须另附依据。

## 两步验收
首次 run 或带同版 PDF 的 verify 会先落盘 PPTX、导出件和 work/review-template.json。尚未逐页核查时返回 1 和 partial，先读取所有问题，再打开各页 PNG 与论文对应位置。完整填写模板副本 work/review.json，每个页面分别记录 layout 和 evidence。未解决问题写入 unresolved，确无问题才写空数组。不得用复制的通过标记代替目检。
再次执行 verify，指定 --pdf /app/output/talk.pdf 复用刚核对的同版 PDF。检查 review-audit.json 与 result.json。稿件、PDF 或任一预览变化需重审。构建非零先查 deck-audit.json，修订再重建，旧稿可打开也不能作完成依据。
