# 可复核的装置图和技术路线图

版本 2.0。适用于有来源材料的可编辑科研图。要求 Python 3.10+，依赖列在 requirements.txt 中，可在允许安装的环境运行 `python3 -m pip install -r requirements.txt`。可选 CairoSVG，另有 PyMuPDF 渲染路径。使用本机获许可的字体。中文环境可安装 fonts-noto-cjk 后用 `fc-match 'Noto Sans CJK SC'` 确认，再在计划的 font 中指定字体并逐字复查。源代码、图元和下列合成示例随本目录维护。无网络调用。

## 独立运行

```sh
python3 scripts/atlas.py examples/input.json --case examples/case.json --work demo/work --out demo/out
python3 examples/replay.py
python3 examples/verify.py
```

示例输出包括可拆分的 figure.svg、等尺寸 figure.pdf、300 dpi 的 figure.png、source-map.json、bindings.json、revision.json、figure-plan.json 和带原合同字段的 result.json。重建时用新目录。装置示例含三个部件和三条线，虚线只在读数被截断时从显示器返回传感器。将首边接到未登记的端口或调换返回端点应报 partial。另用以下命令生成技术路线示例。预期索引后有两条平行支路，发布要求两项都完成。

```sh
python3 scripts/atlas.py examples/branches.json --case examples/case.json --work demo/branch-work --out demo/route
```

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

使用与生成相同的 atlas.py 命令，传入真实 --case 和 --root。attrs 只写需改属性。绑定可写 attrs、parent、legend_id 和 channel。对已有正交图可登记 nodes 的 box_id、edges 的 wire_id 做几何反查。没有登记这些字段的外部路径只能逐项看图。before.svg 与原始摘要供回退。重跑 --verify 时核对计划、来源、导出摘要和逐项 XML 差异。replay.py 实际修改一处文字，再人为改动非授权颜色，检查能否发现。

## 边界和维护

普通矩形、单层父组、简单正交连线和本地文本可用集成路径。端口方向与箭头端符检查限于声明的同一坐标系。自定义曲线、带变换或无 ID 的原件、EPS/TIFF、专色与嵌字要求按 DELIVERY.md 走专用工具并看真实输出。静态引用命中、字体名称或 XML 正确均不证明科学解释和最终可读性。复杂比例、插图和表格按实际来源在可编辑图元上处理。文字超框时改断行或布局。无可行路径时增加节点间距或调换路由次序。原图缺失则说明缺口，保留能核实的部分。维护新图元或线型时同步改 symbols.py、scene.py、layout.py、subject.py 及示例。
