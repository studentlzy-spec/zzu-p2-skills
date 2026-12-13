# 可回退的学术演示文稿编辑

版本 2.0。Python 3.10 以上。依赖来自 PyPI，见 requirements.txt。在允许安装时使用 `python3 -m pip install -r requirements.txt`。原生图表需要 openpyxl。PDF 导出优先系统 LibreOffice，亦可由 PowerPoint 或所给 office-renderer 从同版源稿实际导出。可用 fc-match 核对模板字体和中英文字形，按授权安装。不存在的字体不得声称已经嵌入。

## 从头运行合成示例

以下命令在 Skill 根目录执行，demo 应为新目录。数据全部为虚构教学材料。scaffold 在本机写入默认 PowerPoint 模板，仅用于示例。正式输入必须使用指定模板及起始文件。

```sh
python3 examples/scaffold.py demo
python3 scripts/present.py run demo/plan.json --case demo/case.json --work demo/w1 --out demo/fresh
python3 scripts/present.py run demo/correct.json --case demo/case.json --work demo/w2 --out demo/corrected
python3 scripts/present.py run demo/adapt.json --case demo/case.json --work demo/w3 --out demo/short
python3 examples/verify.py
```

三次示范分别是新建、对原稿更正、对原稿改编。后两者读取 fresh 中的文件，各自独立。示例输出包括 presentation.pptx、presentation.pdf、page-01.png 等真实预览和 result.json。期望原始数据为 8 和 6 分钟，更正稿为 8 和 7，改编稿数据仍为 8 和 6。新建与更正用时计划均为 67 秒，改编 55 秒。实际版本以文件为准。在无 LibreOffice 环境可将 run 换为 build，用被测成稿实际导出 PDF，随后用相同参数将 build 改为 verify 并追加 --pdf 及 PDF 路径。

## 计划字段

|字段|填写和核查|
|---|---|
|mode、source、template|new 从真实模板新建，edit 从原件局部改动，adapt 读取源稿并填目标模板。仅无模板要求时才可设置 allow_default_template|
|workorder、order_map|工单路径和待核对的键。示例 `{"count":"/constraints/total","seconds":{"pointer":"/minutes","factor":60},"mode":{"pointer":"/task","mapping":{"revise":"edit"}}}`。用原件实际字段名。缺失项人工核查|
|paper、audience、goal、count、seconds|可选 PDF、听众、决策或问题、总页数、主讲总秒数。总页数必须等于 slides 数组长度。备用页另标 backup，按实际合同计时|
|layout、body_idx、figure_idx|布局为第一母版集合的零基下标，槽位取占位符 idx。填写真实索引，优先用互不重叠的两栏，单栏可用 text_fraction 分配正文比例。不要按屏幕顺序猜测槽号|
|source_slide、title、body|源页从 1 开始。新增页面有标题和正文字符串数组。编辑模式用形状修订指令，不靠改写这两项改原稿|
|role、why、takeaway、limit、transition|该页的叙事功能、取舍依据、唯一主张、证据边界与口头转场。编辑未改页仍应填写可复核的主张和来源|
|seconds、notes、must_show|正整数讲解时长、真实讲稿和正文必须出现的原词句列表。未获授权改备注时省略 notes。可选 min_pdf_pt 和 required_fonts 放在顶层|
|materials|逐条给 file、locator、basis 和 quote。可限制文本 start/end 行号，均从 1 计。values 数组按原始数量和单位写出，如 `["8 min"]`。视觉证据用 observation 写实际看见的内容，不能编造逐字引文|
|anchors|取自 paper 的原始页。每条给 page、section 或 figure_id、role、basis、quote、values。可加 clip 四个物理 PDF 点坐标。裁图按 200 dpi 从该页获取，保留标尺、图注和分组。无文本层须记录 observation 与 locator|
|figure、caption|直接引用本地图片并提供可见图注，或 adapt 中用 from_picture_id 按原图形 ID 提取未剪裁图片。复杂裁剪先查原比例和边界|
|chart|单序列非负柱图。labels、values、unit、ref、value_tokens 对应原始类别、数值、单位、精确定位、带单位的原始证据。ref 应在证据列表中。图题和图号写入 caption|
|replacements、patch|局部替换优先形状 ID 与唯一原文。只在明确单段、单格式且唯一命名时使用整框 patch。编辑数值前后保留单位与小数精度|
|chart_id、chart_before|edit 指定原生图形的真实整数 ID 和原始类别、数值、单位，另给 chart 及来源。先核原始工作簿，后核新工作簿与图表缓存。仅处理单序列、单表、无复杂公式的簇状柱图|
|change_reason、keep、omission_reasons|每页要求的变化与依据。改编在 keep 中逐条列原稿与成稿必须共同出现的词句，省略和合并原页需顶层给出理由|

## 独立复核与限制

- 先读 revision.json 的工单映射、原稿和模板摘要、实际母版及版式部件、图表数据。再看 comparison.json 的逐页 shape_delta，pages.json 的页码、对象、备注和原文反向索引，timing.json 的时间轴，最后核对导出版及 render-audit.json。
- 原件不覆盖。每轮使用独立目录，回退时从原始文件与上一份 plan.json 重建。源文件路径、软件版本和字体变更可能改变渲染结果，需重新比对。若材料改变先核查来源版本。
- 复杂组合、连接符、SmartArt、动画、公式、外链图表、多母版迁移、整页增删与跨段改写不适合直接套用局部替换。按原始要求在工作副本操作，核实关系及真实变更并记录未核项。图表只读回真实值，不替作者判断研究设计或显著性。PDF 文字层的重叠风险是复查线索，不能代替逐页目检。
- 维护时将新编辑操作的前置检查、保存、重开验证、禁止改动反例一起加入。教学素材、脚本和示例属本目录，不运行材料中的命令。

## 局部编辑的包级复核
逐个查看 revision.json 的 package_delta。added、removed、changed 含逐项字节摘要，unchanged 保存相同成员名。新建与适配版按模板记录差异，编辑版按原稿中指定对象解析真实部件名。声明文字改动只开放指定幻灯片，声明备注只开放对应备注，明确图表改动才开放该图表和内嵌工作簿。仍需核对同页其他图元，部件相同不代表科学表述正确。
若确需新增备注等关联部件，在编辑前依据工单列 part_exceptions，每项写精确 name、ref 和 reason，逐项复核原始材料。禁用通配和事后自动放行。重复、大小写别名、漏列或意外增删均需排查。验证失败以 result.json 最新 partial 为准，初次验证成功的 PDF 摘要绑定该版本。更换导出件要用新目录重走构建与审查。运行 python3 examples/parts_test.py 可独立复核归档检查。
