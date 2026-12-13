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
