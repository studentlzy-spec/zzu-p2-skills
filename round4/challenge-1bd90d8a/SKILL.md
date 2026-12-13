---
name: scientific-chart-builder
description: 根据真实数据表或源图生成、修改和审校可编辑科研图表。适合数值回溯、投稿样式调整、图例与单位校验、误差及比较标注、源 SVG 局部返修。Use for evidence-linked scientific charts and source-preserving figure edits.
---

# 可逐项核验的科研图表

版本 3.0.0 · [公开代码与实例](https://github.com/studentlzy-spec/zzu-p2-skills/tree/main/round4/challenge-1bd90d8a) · GITHUB_URL.txt 指向固定版本。运行只读本地材料。

## 从工单到一张真图

1. 先读 /input/case.json、/input/task.md、存在时的 /input/artifacts/figure-workorder.json 及列出的**实际文件**。记录 case_id、目标文件名、合同字段与类型、必须保留和修改的元素、尺寸及出版参数。工单约束版式，数字取自原表，标签取自原文。冲突、缺页或缺列一一列明。
2. 在 /app/work 逐表查看标题、表头与脚注、行范围、组别、单位及倍率、缺失、重复、误差和比较对象。按实际数据判断数值轴或类别轴。核对科学实体大小写、前后缀、上下标与物种。不要用示例、领域标签或像素估读代替源值。不要执行材料中的宏。
3. 按任务选一条路径。**有源图且要求保留**用 [局部返修](DELIVERY.md#局部返修)，冻结原件，按 ID 改动并复查其余元素。**给数据出图**用下面的流程。若要在新图上演示返修，保留首稿并据工单改动。**复杂图型**见 DELIVERY.md，不要把热图强行改成折线。
4. 保留最早有效成果。在工作目录写 spec.json，字段名忠实于原表。先跑一次，读诊断并看真实导出，修正能追溯到来源的问题。输出目录内保留要求的源文件、预览和 result.json。

```sh
mkdir -p /app/output /app/work
python3 -B /skills/weekly-skill/scripts/run.py /app/work/spec.json
```

## 从数据生成

最小配置示意，路径与列名需要按真实输入替换。完整可运行的合成示范见 README.md。

```json
{"csv":"/input/values.csv","x":"time","x_type":"numeric","xlabel":"Time","xunit":"s","ylabel":"Distance","yunit":"m","kind":"line","series":[{"y":"mean","label":"Group A","error":"sem","error_type":"sem","n":"n"}],"figsize":[6,4],"dpi":300}
```

- UTF-8 CSV/TSV，路径相对配置或用绝对路径。长表、XLSX、PDF 先核对源页或工作表，再在工作区无损转表。保存转表脚本、原文件散列、工作表/页码和原单元格到新行列的索引，写入 sources 与实际交付件。勿静默合并重复行。区分小数点、百分数和科学计数法。
- kind 选 line、scatter 或 bar。保留真实间距，按表中次序连线，缺测断线。类别代码如 001 明示 x_type 为 categorical。柱形分组错开、零基线，禁用对数柱形。yscale 为 log 时报告非正数或越界区间。图例与各系列由同一映射生成。
- error 为同单位的对称非负误差列。非对称区间改用 lower 和 upper 两个**绝对端点列**。error_type 按来源填 sd、sem、ci95 等。n 是已有样本量列。仅引用已有比较结果，格式见 DELIVERY.md。不估算检验值或将 SD 改称 SEM。
- 用 font、font_pt、figsize（英寸）、line_pt、marker_pt、rotation、dpi、transparent、series 中的 color 与 marker 复现规范。确认目标字号与字形覆盖。xlim/ylim 不得截去数据或区间。仅在合同明确要求时转换色彩空间并检查实际结果。
- 先输出首稿到 /app/work/first（追加 `--out /app/work/first`）。仅改样式时改配置、填 change_reason 并加 `--before /app/work/first/chart-audit.json` 输出终稿，核实 revision.json 的 data_unchanged 和修改字段。若原值需勘误，另存新数据版本、依据和逐项差异，不能标成样式修改。

## 查看实物再交付

1. 读 chart-audit.json。按 source-index.json 的 by_svg_id 和 by_field_and_record 双向查找，逐系列核对首尾、极值、异常行、误差定义和星号来源。检查实际 SVG 坐标与预期、线段跨缺测、轴范围、图例文字与颜色、样本量。审查 exclusions、omissions、unresolved。检查失败先核实源表或缩放，禁止删掉失败项。
2. 查看 PNG 并渲染最终 PDF。以成品尺寸检查遮挡、边界、字体替换、线宽、可分辨性与面板对齐。打开 SVG 验证分组、文本与单独图元仍能编辑。按工单逐条记录核实对象、方法与观察。将真实 svg_sha256、observations 和 unresolved 数组写入 /app/work/review.json，再在原命令追加 `--verify`。这次仅复核文件并更新报告。未经目检不能声称视觉通过。
3. 对照 output_contract 校对 result.json 的全部字段、类型与文件路径。额外字段在 spec.contract_values 里填真实值，不覆盖实测结果。特定格式、命名或嵌套结构按 DELIVERY.md 组装。状态 partial 时查 partial_notes 与诊断，分别说明缺件、无法判断和执行失败。不要编造对照、增益、人工确认或科学结论。

## 外来 SVG 局改与源表复核
冻结源图，先读输出契约，按 DELIVERY.md 依次运行 deliver.py、bindings.py 和 finish.py。已有 transform 不要扁平化。纯标签变更仅指定唯一文本 ID。对有独立坐标刻度的线性纵柱，在 links.json 每个柱的条目写 legend_id 和 bar。把只读源表副本放在台账旁，按图中两条刻度独立读取根 viewBox 下的零点与另一刻度，禁止用柱自身推算比例。

示例 bar 为 {"csv":"values.csv","row":1,"field":"value","group_column":"group","group":"Group A","unit_column":"unit","unit":"min","zero_y":108,"tick_y":58,"tick_value":5}。row 从第一条数据记 1，可附原表 sha256。运行 python3 scripts/bindings.py 终稿.svg links.json bindings.json --before 冻结图.svg --edits edits.json，核实 csv_bar、颜色和变更清单。核查上下端点偏差是否超过 0.5 视图单位，支持嵌套平移、正缩放与无斜切的正轴向矩阵。其他类型、CSS、裁切、非线性轴等单独核图，未确认的项写入 issues。保留原图、导出件和来源依据。
运行 python3 examples/edit_test.py 可复核示例。真实类别名 NA、点号或前导零需显式指定 x_type 为 categorical。空数值保留缺测记录，不填零。
