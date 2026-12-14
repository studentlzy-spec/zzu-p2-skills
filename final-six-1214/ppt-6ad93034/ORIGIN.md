# 来源与修订

以[先前公开的同题实现](https://github.com/studentlzy-spec/zzu-p2-skills/tree/bf215690268ccac8d950639cdba54d33032faff7/ppt-6ad93034)为基础。保留原有通用流程，修订内容和使用边界如下。

先区分生成、改编与局部修订。改编带原生图表的稿件时，从 Skill 目录运行 `python3 -B scripts/media_inventory.py /input/artifacts/starting-deck.pptx`。按实际源文件替换路径。核对源页标题、系列、单位、图例和图号，将目标图的 selector 直接合并入该页 plan.slides 项。`source_slide` 是从 1 起的页号，`source_chart_id` 是该页整数形状 ID。仅适用于 adapt，不与 chart 或 figure 同时指定。多图先定位，不按顺序猜。

保留图表时迁移原生 XML 与嵌入 XLSX，检查 comparison.json 和成稿，打开图表编辑数据并核对工作表。外链或复杂组合对象无法确认时保留原件并报告缺口，不联网追数据。若工单要求改数值，走下文 edit 路径，同步图表缓存、嵌入表、可见数值与讲稿，对比未授权对象。逐页核对导出稿有无轴题、脚注或边界说明丢失。

## 合成样例复核

在合成的三页改编稿上，逐页查看 PowerPoint 实际导出的 PDF。第二页保留原生图表和嵌入工作簿。核对源稿和成稿的图表 XML 与工作表内容，检查页标题与读数、单位和适用范围一致。

原生图表迁移还参考了[同仓库的模板迁移工具](https://github.com/studentlzy-spec/zzu-p2-skills/tree/b03fcd8f7444af2b4dff8983a8e8c7d16a062797/ppt-710fbc72)。
