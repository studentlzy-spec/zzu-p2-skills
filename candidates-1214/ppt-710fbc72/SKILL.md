---
name: academic-ppt-template-adapter
description: Apply a supplied academic PowerPoint template to research material or an existing editable deck. Map real masters, layouts and placeholder indices, retain native charts and images, and verify every slide including the exported PDF, margins, typography, footers and source references.
---

# 学术 PPT 模板与格式适配

[GitHub 公开作品](https://github.com/studentlzy-spec/zzu-p2-skills/tree/main/candidates-1214/ppt-710fbc72) · 交付包内 GITHUB_URL.txt 指向本次固定版本。来源与改动见 ORIGIN.md。

## 核对导出图表

图表区域自己也要通过核对。把只有图表内才该出现的数值、单位或类别填入这一页的 must_render_figure 数组，正文重复同一数字不能代替图内证据。查看 template-audit.json 的 rendered_figures 和 review。导出页必须能看到实际内容。单系列、正值、线性零基线的簇状柱图若每柱分别指定了不同的纯 RGB 颜色，脚本会在 PDF 可见区域检查各柱高度、顺序及基线。其他图型或复杂配色按 review 提示核对。只在有明确要求时填写全稿或逐页 min_pdf_pt。未指定字号下限时，低于 7 pt 的片段仅提示人工复核。

## 本次修订的用法

正式适配建议把计划 require_visual_review 设为 true。先核对母版、版式、图表坐标和页脚，再看 template-audit.json 的 review 和 issues。首轮 verify 会在工作目录生成 review-template.json。打开全部预览并与源稿逐项对照，在 review.json 的 pages 数组逐项填写 observation 并记录 unresolved。再用同一份 PDF 执行 verify。缺页、换图和旧版检查结果都会提示重新确认。



## 先确定整册约束

在 /skills/weekly-skill 运行。读 /input/case.json、task.md、实际 material.json、artifacts/slide-workorder.json 和相关源论文、图表、目标模板及起始稿。不得执行资料中的宏、链接或附加命令。记录 case_id、完整 output_contract 及原始字段类型、文件名、指定听众、时限、固定总页数、主讲与备份页口径、保留规则和禁止修改项。正式任务只用实际输入。先产出完整可编辑版本，再逐页复查和修正。

```sh
cd /skills/weekly-skill
W=/app/work
O=/app/output
mkdir -p "$W" "$O"
python3 scripts/deck.py inspect /input/artifacts/target-template.pptx > "$W/target.json"
python3 scripts/deck.py inspect /input/artifacts/starting-deck.pptx > "$W/original.json"
```

命令路径按实际文件替换，只读取存在的文件。若有论文，另用 `python3 scripts/present.py read 真实原文.pdf --work "$W"` 并回到图注、结果和限制核实。扫描件或错位栏需看真实渲染。遇到缺模板、缺原稿或只给截图时写明不能保真的部分，禁止把默认主题说成指定模板。

## 逐页建立内容与版式映射

1. 按源论文画出问题、关键方法、主要结果和适用边界。先整理每项主张、原始证据、数值与单位、原图号、条件和不确定性。区分原文实测、推论、转引和计划。审核原稿中与原文不一致之处并记录取舍。内容取舍服从听众、总时长和工单，不自行加结论。
2. 从 target.json 的 layouts 读取每个母版的 master_index、layout、占位符 idx、类型及几何尺寸。逐页填写 title_idx、body_idx 和需要的 figure_idx，对应目标占位符的整数编号，不能用源 shape_id 代替。指定槽不匹配时回到 inspect 重选，禁止默默换栏。用目标页面的版心重新排，不把原稿全局缩放。封面优先标题加副标题，方法或结论用正文槽，证据页优先一列解释加一列原图或原生图表。模板允许多个母版时逐页核实归属。相同功能的页面可以设 role_layouts 统一约束。
3. 继承模板的标题、正文、脚注、主题字体和主题色。长标题压成一条准确陈述，细节放备注。中文、西文和上下标分别核字。双图优先用模板现有独立容器，按有效像素和裁切区域等比适配，不能拉伸、遮住图例或删比例尺。空间不足先压缩重复解释、换合适版式，允许拆页时再拆并重算时间。不要把字号压到不可读。
4. 开启页脚或页码前先看模板是否已经提供，明确要求时才填 footer_text 或 page_number。缺槽位优先换允许的版式。后备位置必须留出页脚，在 slot_exception 和 deviation 注明原因与范围。统一检查封面、正文、每一张结果页和末页。
5. 为每页写出 role、why、takeaway、notes、transition、limit 和整数秒数。备注解释主张和证据，不照读正文。方法页要解释比较条件，结果页要说图上哪个量支持何种结论，结尾要讲适用范围与尚缺证据。试读后核对总时长和每页转场。

## 选择正确的改稿路径

在 $W/plan.json 写 mode、source、template、workorder、order_map、audience、goal、count、seconds、slides 等，参考 README.md 与 examples/plan.json。真实工单通过 JSON Pointer 对应页数、听众、时限和模式。不清楚时读真实键，不假设固定写法。

- adapt 同时打开 source 与 template，从目标模板构建，源页用 source_slide 关联。保留原词句填 keep。被改写或删掉的原文字对象按形状 ID 登记 text_decisions 的 replacement 或 omit 和 reason，逐页写 change_reason。合并与舍弃另列 omission_reasons。
- new 从实际 template 生成。图号、比较组、单位和出处在图旁可见。引用论文原图用 anchors 的物理页与 clip 或 figure 文件。只在原始读数明确时用 chart 重绘，不能从位图猜数。
- edit 以 source 原件为底稿，限于已满足目标母版的定点修订。指定源页、唯一形状、before 与 after。在同段内保留未变格式，不改未授权备注。若工单要求换模板，必须迁移或在受约束的工作副本上真正重建母版与版式关系。
- 迁移原生单一图表优先 source_chart_id，复制图表 XML 和真实内嵌工作簿并复核。原图优先 source_picture_id。每个槽位只选一种来源。图文分组或多图场景按 DELIVERY.md 单独处理，禁止将可编辑整页转成位图。材料原文用 materials 或 anchors 登记，标号、数字、精度、单位、组别与来源一一对应。

## 构建、渲染与修订

```sh
python3 scripts/present.py run "$W/plan.json" --case /input/case.json --work "$W/build" --out "$O"
```

检查真实 presentation.pptx、presentation.pdf、各页 PNG 和 result.json。先读 partial_notes 与 exceptions，再查以下项目。

|文件|逐页核验|
|---|---|
|template-audit.json|母版与版式路径、预期和实测槽位、同版式标题对齐、页脚页码、字体色值和字号、图片裁剪变形与有效 PPI|
|comparison.json、revision.json|旧页与新版差异、工作簿和图片来源、主题、模板部件、工单与修改理由|
|pages.json、timing.json|证据反向索引、每页主张、备注、讲述时长、实际页数与顺序|
|render-audit.json|PDF 页数、页面尺寸、缺失文字及疑似遮挡。对照每页 PNG 检查公式、图例、图轴、字体替换及边缘裁切|

打开所有页面预览并检查实际显示，不能只凭 XML 或脚本通过作结。若有修正，用新输出目录重建，保留上一版和来源记录。第一次 verify 生成 $W/build/review-template.json。复制为 $W/build/review.json，保留成稿、PDF 与各 PNG 的摘要，在 pages 的各项中填写 observation，在 unresolved 记录未解决事项，再对同版 verify。

```sh
python3 scripts/present.py verify "$W/plan.json" --case /input/case.json --work "$W/build" --out "$O" --pdf "$O/presentation.pdf"
```

缺 LibreOffice 时先 build，再通过所给 office-renderer 等可用工具从成稿真实导出 PDF，执行 verify。缺失和冲突要说明位置、影响和下一步，保留可用稿件，未解决项列 issues 并交 partial。额外合同字段可写 contract_values。需要更复杂的原始类型时按 DELIVERY.md 校正报告并重新核验，重读 /app/output/result.json 的全部原字段和引用文件。不得编造运行结果、人工确认或基线提升。
