# 把科研材料迁入真实演示模板

版本 2.0。适用范围包括真实母版和占位符驱动的 PPTX 迁移、从论文新建和保留原稿的局部修订。需要 Python 3.10 以上及 requirements.txt 所列 PyPI 包。允许安装时执行 `python3 -m pip install -r requirements.txt`。使用系统 LibreOffice 或同版 PowerPoint 导出 PDF。按许可证准备字体，使用 fc-match 确认中英文、数学符号和字重。未安装的字体不能假定存在。

## 最小示例

运行位置是 Skill 根目录，demo 必须是新目录。scaffold 生成虚构的输入稿与新的目标模板。源稿为 4∶3，模板为 16∶9，使用封面、单栏和分栏三种版式。第三页包含原生柱图及其 XLSX。以下输入和预期结果只供复现接口。

```sh
python3 examples/scaffold.py demo
python3 scripts/deck.py inspect demo/template.pptx
python3 scripts/deck.py inspect demo/source.pptx
python3 scripts/present.py run demo/plan.json --case demo/case.json --out demo/out --work demo/work
python3 examples/drift.py demo
python3 examples/verify.py
```

示例输出包括 demo/out/presentation.pptx、同名 PDF、四张 PNG、template-audit.json 与 result.json。四页讲解时长共 90 秒。第三页的模板对象 idx 2 含原生图表，来源为第 3 页形状 5。比较图表与内嵌工作簿的摘要。第 4 页把笼统标题换成具体限制，决策单逐项记录。无 LibreOffice 时用 build 代替 run，从上述实际成稿导出再传给 verify 的 --pdf。正式任务不要运行示例脚本替代真实材料。

## 输入字典

|字段|含义|
|---|---|
|workorder、order_map|实际工单文件和约束路径。例 `{"count":"/constraints/pages","seconds":{"pointer":"/minutes","factor":60}}`。支持 mapping 做明确的原始枚举换名。只有被映射的键做自动比较，其他约束仍要读原件|
|mode、source、template|adapt 开源稿并用真实模板承载，new 从真实模板建稿，edit 只改原稿授权对象。保留完整原件，输入路径为绝对路径或相对计划文件|
|audience、goal、count、seconds|听众、目的、固定总页数、主讲秒数。每页 seconds 是正整数，backup 只在原工单不计时的附页上使用|
|master_index、layout|inspect 输出的母版索引和该母版内版式索引，都从 0 开始。role_layouts 可按角色指定 [母版,版式]|
|title_idx、body_idx、figure_idx|目标的真实占位符 idx，与形状 ID 分开。优先使用非重叠双栏。单一正文区可用 text_fraction 设正文占比，取 0.2 到 0.8，保留间距与图注空间|
|source_slide、keep、change_reason|源页从 1 计。keep 是原稿和成稿中都要原样出现的短语，change_reason 写本页重排和修订理由|
|text_decisions|按原文形状 ID 字符串登记变更，写 reason 和 replacement 或 omit。替代文案要真实出现在成稿。旧页未映射时增加 omission_reasons|
|role、why、takeaway、title、body|页面功能、选取理由、主张、标题和正文字符串数组。主张保留条件和不确定性。讲稿写入 notes，边界写 limit，转场写 transition|
|paper、anchors|原文 PDF 与定位数组。每条有物理 page、role、basis、section 或 figure_id、quote、values。可选 clip 为 PDF 点坐标。无文字层时提供 observation 与 locator。图注要保留原始编号和单位|
|materials|本地文本证据数组，逐条写 file、locator、basis、quote，start/end 是从 1 起的含端点行号。values 写完整带单位文字。must_show 和 must_render 分别指在原生页和 PDF 中须出现的字符串列表|
|source_chart_id、source_picture_id|起始稿中的真实整数 ID，只在 adapt 用。图表含内嵌工作簿，原图须未旋转、未裁切。目标使用已有槽位。额外支持直接引用 figure 或按表提供单序列 chart，四种来源互斥。图注填 caption|
|footer_text、page_number|模板具有对应槽位才可启用。前者为原文指定的页脚，后者为是否填当前物理页号。已有静态页脚、封面不计数、自定义起始页须另核|
|slot_tolerance_pt、aspect_tolerance|默认位置容差 1 点，图片相对宽高比偏差 0.015。作为复核提示，用实际工单给出的容差优先|
|min_ppi、min_pdf_pt、required_fonts|按工单提供最低有效分辨率、最低 PDF 文字字号、必备字体列表。字体名称可能有别名，上下标需另核。实际渲染页记录每个文本片段的颜色与大小|
|uniform_background、contrast_floor|只在页面确为均匀背景时写真实十六进制背景色。对比度低于设定值的文字列入 review。图像、渐变和局部色块上的文字逐项看图|

## 复核和维护

对照原稿、模板和真实最终页面。title/placeholder 的实际位移、图片拉伸、末页页脚及错误数据不应被“文件可打开”掩盖。drift.py 在副本移动末页标题并改错页码，检查可定位到第 4 页。verify.py 检查原图保留、错误图像替换和不存在的图形 ID。每次加版式、图表类型或脚注规则时补一个完整复现例和一个错误副本。图象辨识、复杂裁剪、主张正确性、动画及投影可读性需要实际查验。保留原始计划与源稿便于撤销。

## 本轮变化与复核

从真实模板重建并通过四页原生导出复查。视觉检查现在逐页绑定 PPTX、PDF 和 PNG 的文件摘要，修改模板或重新导出后可识别旧版审阅记录。

正式适配建议把计划 require_visual_review 设为 true。先核对母版、版式、图表坐标和页脚，再看 template-audit.json 的 review 和 issues。首轮 verify 会在工作目录生成 review-template.json。打开全部预览并与源稿逐项对照，在 review.json 的 pages 数组逐项填写 observation 并记录 unresolved。再用同一份 PDF 执行 verify。缺页、换图和旧版检查结果都会提示重新确认。

## 核对导出图表

图表区域自己也要通过核对。把只有图表内才该出现的数值、单位或类别填入这一页的 must_render_figure 数组，正文重复同一数字不能代替图内证据。查看 template-audit.json 的 rendered_figures 和 review。导出页必须能看到实际内容。单系列、正值、线性零基线的簇状柱图若每柱分别指定了不同的纯 RGB 颜色，脚本会在 PDF 可见区域检查各柱高度、顺序及基线。其他图型或复杂配色按 review 提示核对。只在有明确要求时填写全稿或逐页 min_pdf_pt。未指定字号下限时，低于 7 pt 的片段仅提示人工复核。

实测保留文字、刻度和图注但盖住一根柱子，检查能定位到第 3 页。四页合成稿原版通过，设置 13 pt 下限后能指出 12 pt 的页脚。
