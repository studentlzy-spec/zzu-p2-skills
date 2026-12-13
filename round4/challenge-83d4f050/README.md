# 通路图符号、区室和版本核验

版本 2.0。适用于有来源材料的可编辑科研图。要求 Python 3.10+，依赖列在 requirements.txt 中，可在允许安装的环境运行 `python3 -m pip install -r requirements.txt`。可选 CairoSVG，另有 PyMuPDF 渲染路径。使用本机获许可的字体。中文环境可安装 fonts-noto-cjk 后用 `fc-match 'Noto Sans CJK SC'` 确认，再在计划的 font 中指定字体并逐字复查。源代码、图元和下列合成示例随本目录维护。无网络调用。

## 独立运行

```sh
python3 scripts/atlas.py examples/input.json --case examples/case.json --work demo/work --out demo/out
python3 examples/replay.py
python3 examples/verify.py
```

示例输出包括可拆分的 figure.svg、等尺寸 figure.pdf、300 dpi 的 figure.png、source-map.json、bindings.json、revision.json、figure-plan.json 和带原合同字段的 result.json。重建时用新目录。示例仅为虚构符号，7 个实体状态、4 个空间区域、两支和一条回边。读图时从 S 沿两支分别走，再看哪个状态通过 T 端回到 S。replay.py 将标题改在工作副本，验证旧文件逐字节不变。随后在合成 SVG 的一条线之上加白色矩形，端点和图元 ID 全部未变，仍能在实际导出的像素上发现缺线。脚本还分别检查错区室、错符号、错分支、反馈断开和实体类型互换。

## 图形约定

每条 nodes 记录 canonical、entity_type、ref、label、id 和 box。物种、别名、状态、条件分别为 species、aliases、state、condition。蛋白使用圆角框，基因使用小圆角框，italic 仅按原始命名规范设置。复合物使用双边框，members 给原始成员清单，来源未给时 members_unknown 另作说明。每个区室使用 groups 的唯一 id，节点指定 compartment。边界区可加 axis_x 并在确有依据的节点启用 spans_boundary。

|edges.relation|kind 与图例|意义限制|
|---|---|---|
|binding|plain，无向实线|只在原文明示结合时使用|
|association|assoc，点线无箭头|关联不能用作有向反馈的证据|
|activation|arrow，实心箭头|明确方向，注明条件和是否直接|
|inhibition|stop，T 形终点|端杠落在被抑制对象一侧|
|modification|modify，菱形终点并写 label|修饰类型来自材料，不隐含正负调控|
|transport|transfer，双箭头符号|两端标明来源和目的区室，核对同一身份|
|recruitment|recruit，点划线、空心圆和箭头|圈靠近目标端，与推测性关系区分|
|proposed|dashed，虚线及不确定性标签|保留假说范围，不表述成观察结果|

图例与线型必须在本次图中有定义。固定图例约定优先，必要时在工作副本一并适配图元和核查规则。上方色块映射 classes，若数据由源表提供，node_table 对应记录的 label、class、value、unit 用原值读回。也可用 amount、unit、data_ref 记录精确带单位文字。must_include 支持 entities 指定类型与区室、branches 指定各有向出口 ID、feedback 指定按环路顺序的边 ID 列表、exclude 指定明确禁画内容。requirements_file 可指定输入目录下已有的独立清单。图面可见性抽检记录在 compliance_checks.actual.pixel_check 中。抽样不能覆盖全部像素，需和真实截图或 PDF 对照。

## 输入字典

|字段|规则|
|---|---|
|title、title_ref、claim、boundary|标题、标题证据、主结论及边界。省略项写 omissions，假设与冲突写 uncertainty|
|citations|原文证据列表。id 唯一。file 是输入根内相对文件。locator 指页、图、行、表格等。PDF 另给 page。quote 按连续文字核查，observation 供视觉证据，sha256 可锁版本|
|nodes|id、label、box、ref。坐标为左上 x、y、宽、高。symbol 可用 sensor、lens、display、document、storage、junction、stage。仅在语义吻合时用。分行用 JSON 换行符|
|edges|id、src、dst、ref、relation、basis。从 encoding 取 kind 或直接写 kind。可选 label、src_side、dst_side、clearance。四侧为 left/right/top/bottom。侧边按中心出入|
|legend、classes|每种实际用到的线型给出唯一解释。分类映射每项需 label 和 fill。画色块和节点使用同一键。不可只靠颜色区分语义|
|groups|id、label、box、members、ref 表示单层明确归属。更多层用自定义具名 SVG 组并核查祖先|
|node_table|file 为 CSV/TSV。列 id,label,class,value,unit 由 columns 指定别名。节点按 id 或 row_id 精确读取，保留原始小数位。新类先核实再扩展 classes。子集选择给 excluded_reason|
|must_include|按工单独立填写 nodes、edges 的 ID 列表、nodes_count、edges_count、labels、connections 等。不要把成品倒推作为标准|
|workorder、order_assert|可选工单相对路径和需要逐键比对的原始键值。未知结构先读实际 JSON|
|stem、width、height、width_mm、dpi|文件基名、视图宽高、物理宽和分辨率。PDF 宽点数为毫米乘 72 再除以 25.4，PNG 宽将 72 换为 dpi 取整。字号点数按视图和实际宽换算|

## 原件修订示例

假定前述示例已经生成，输入目录包含原件和实际修订指令。以下是示例字段，替换为实际文件和工单。

```json
{
  "source_svg":"artifacts/original.svg",
  "change_reason":"Correct the heading only",
  "claim":"Revised heading",
  "boundary":"No other content changed",
  "citations":[{"id":"order","file":"task.md","locator":"heading instruction","quote":"Revised heading"}],
  "edits":[{"id":"heading","text":"Revised heading"}],
  "bindings":[{"id":"heading","text":"Revised heading","ref":"order"}]
}
```

使用与生成相同的 atlas.py 命令，传入真实 --case 和 --root。attrs 只写需改属性。绑定可写 attrs、parent、legend_id 和 channel。对已有正交图可登记 nodes 的 box_id、edges 的 wire_id 做几何反查。没有登记这些字段的外部路径只能逐项看图。before.svg 与原始摘要供回退。重跑 --verify 时核对计划、来源、导出摘要和逐项 XML 差异。replay.py 实际修改一处文字，遮挡连线后重导出，检查像素能否揭示缺线。

## 边界和维护

普通矩形、单层父组、简单正交连线和本地文本可用集成路径。端口方向与箭头端符检查限于声明的同一坐标系。自定义曲线、带变换或无 ID 的原件、EPS/TIFF、专色与嵌字要求按 DELIVERY.md 走专用工具并看真实输出。静态引用命中、字体名称或 XML 正确均不证明科学解释和最终可读性。复杂比例、插图和表格按实际来源在可编辑图元上处理。文字超框时改断行或布局。无可行路径时增加节点间距或调换路由次序。原图缺失则说明缺口，保留能核实的部分。维护新图元或线型时同步改 symbols.py、scene.py、layout.py、subject.py 及示例。

## 八种符号和最终证据
优先保留来源图例。新画时可用 binding 对应 plain 无向实线，association 对应 assoc 无向点线，activation 对应 arrow，inhibition 对应 stop，modification 对应 modify 菱形并标名称，transport 对应 transfer 双折角，recruitment 对应 recruit 圈加点划箭头，proposed 对应 dashed 虚线箭头。附词义和证据范围。转运前后须有独立位置记录，推测不可冒充实测。点划线和符号须同时检查彩色及灰度。加载 examples/notation.py 可单独验证八种符号及对应反例。
表驱动示例为 examples/table.json 和 states.csv。源表以唯一键读入，保持小数位和单位。对不在表中的独立节点须填写 table_exempt_reason 和 ref。每个 source_cell 追到记录、列值和表摘要，再核颜色与分类图例；区分数值缺测与单位遗漏。导出后重开 PDF 和 PNG，重点看文字、线端、端点落位和虚线间隙。像素采样只覆盖原生几何与足够长的线段。
外来图没有可信几何时 pixel_check 为 not_run。首次保留文件并标 partial。打开 before.svg、终稿和两种导出，逐项确认允许修改的 ID、端符、图例、文字与遮挡。review.json 必须记录实际 svg_sha256、png_sha256 和 pdf_sha256、具体 observations 数组及 unresolved 数组。用同版 --verify --review 重验。人工观察不能改写未运行的像素检查。

## 复核实例
python3 examples/notation.py 在临时目录里生成虚构符号图，八类关系各检查一次错语义、一次错图元。python3 scripts/atlas.py examples/table.json --case examples/case.json --work demo/table-work --out demo/table-out 会实际读取七条合成记录。检查 source-map.json 的 cell-b 和画面中的 0.80 au。更换单位、小数位或重复指向别行应触发问题。不以合成例估计真实得分。
