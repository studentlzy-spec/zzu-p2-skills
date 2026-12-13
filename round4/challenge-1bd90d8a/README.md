# 科研图表与来源索引 3.0.0

从表格生成可编辑矢量图，按图元查回原始记录，返修时检查数据是否漂移。Python 3.10+，依赖及版本范围见 requirements.txt。可用 PyPI 时执行 `python3 -m pip install -r requirements.txt`。已有 SVG 的导出可选 CairoSVG，另有 PyMuPDF 后备。不依赖网络服务。默认字体为 Matplotlib 自带 DejaVu Sans。需要中文时在有相应授权的系统字体中选用如 Noto Sans CJK SC，配置 font 并复核实际字形。

## 最小演示

从包根运行，两个数据集均为教学合成。例子不涉及正式测试。

```sh
python3 -B scripts/run.py examples/grouped.json --case examples/example-case.json --work demo/work --out demo/figure
python3 -B scripts/chart.py examples/demo-spec.json demo/line
python3 -B examples/verify.py
```

第一条示例生成 chart.svg、chart.pdf、chart.png、figure-spec.json、chart-audit.json、source-index.json、revision.json 和 result.json。示例预期是两组三个类别共六根柱，六个区间。s0-r1 对应 record.csv 中 A 的 7.1，95% 区间为 5.2 到 9.4。第二系列是 SEM。annotation@1 对应已有比较文本和括号。第二条只画折线并生成审计文件，第三条演示如何避免缺测使时间轴变成等距类别，以及如何保留类别编码前导零。

实际使用请阅读 [SKILL.md](SKILL.md) 和 [DELIVERY.md](DELIVERY.md)。坐标检查专用于本包生成的图，通用 SVG 请走局部返修流程。

## 外来 SVG 局改与源表复核
冻结源图，先读输出契约，按 DELIVERY.md 依次运行 deliver.py、bindings.py 和 finish.py。已有 transform 不要扁平化。纯标签变更仅指定唯一文本 ID。对有独立坐标刻度的线性纵柱，在 links.json 每个柱的条目写 legend_id 和 bar。把只读源表副本放在台账旁，按图中两条刻度独立读取根 viewBox 下的零点与另一刻度，禁止用柱自身推算比例。

示例 bar 为 {"csv":"values.csv","row":1,"field":"value","group_column":"group","group":"Group A","unit_column":"unit","unit":"min","zero_y":108,"tick_y":58,"tick_value":5}。row 从第一条数据记 1，可附原表 sha256。运行 python3 scripts/bindings.py 终稿.svg links.json bindings.json --before 冻结图.svg --edits edits.json，核实 csv_bar、颜色和变更清单。核查上下端点偏差是否超过 0.5 视图单位，支持嵌套平移、正缩放与无斜切的正轴向矩阵。其他类型、CSS、裁切、非线性轴等单独核图，未确认的项写入 issues。保留原图、导出件和来源依据。
运行 python3 examples/edit_test.py 可复核示例。真实类别名 NA、点号或前导零需显式指定 x_type 为 categorical。空数值保留缺测记录，不填零。
