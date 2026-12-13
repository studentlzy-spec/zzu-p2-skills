# 数据回查与交付

## 字段规则

| 需求 | 参数与检查 |
|---|---|
| 坐标 | csv、x、xlabel、ylabel、series[].y 是基础字段。x_type 可用 auto、numeric、categorical。delimiter 可显式指定。单位填 xunit、yunit，避免重复标注。 |
| 量值与误差 | 比较表头和脚注。error 指幅度，lower/upper 指上下界，两者互斥。逐行核对区间包含观测中心及轴范围。n 是列名，组内变动时逐点标出。 |
| 已知比较 | examples/grouped.json 中 left/right 各为 [系列下标,数据记录号]。系列从 0 开始，记录从 1 开始且不含表头。source_row 和 column 指向标签原格，basis 说明两组含义与比较依据。脚本只转录已有值。固定 ylim 或复杂嵌套标注需定制并检查留白。 |
| 出版 | 缺省 6.4 × 4.2 英寸，150 dpi，白底。按目标改写。bar_width 是最小相邻间距的比例，默认 0.76。透明背景查 alpha，PDF 检查字体及页尺。SVG 保留 text，接收方需具备对应字体。RGB 输出不能直接宣称 CMYK。 |

## 局部返修

先在工作区比对原图与源表，列出目标 ID、禁止修改的 ID、修改理由与原始定位。选定实际 text 或 tspan。edits.json 例 `[{"id":"caption","text":"Visit B"},{"id":"key","attrs":{"fill":"#165b6a"}}]`。ledger.json 是预期图元清单，例 `[{"id":"caption","ref":"labels.csv B2","text":"Visit B"},{"id":"barA","ref":"values.csv C3","parent":"data","legend_id":"key","channel":"fill","attrs":{"height":"42"}}]`。高度须依原轴比例换算，不能直接当数值。保留未改项以核查误改。使用全新输出路径。

```sh
S=/skills/weekly-skill/scripts
O=/app/output
W=/app/work
python3 -B "$S/deliver.py" /input/original.svg "$O" --stem figure --edits "$W/edits.json" --dpi 300
python3 -B "$S/bindings.py" "$O/figure.svg" "$W/ledger.json" "$O/bindings.json" --before /input/original.svg --edits "$W/edits.json"
python3 -B "$S/finish.py" /input/case.json "$W/report.json" "$O"
```

第三条命令前查看前两份审计文件和真实图面，按下一节写报告。bindings 检查唯一 ID、文字、指定属性、所属组、直接图例色及包含无名子项在内的 XML 差异。样式表继承、变换矩阵、剪裁、渐变须另行解析并目检。复杂编辑需在工作副本执行，解释结构差异。仅有位图时保留原图，根据真实数据重建可编辑部分，不能称为原矢量图无损修改。

## 自定义图与结果

热图按源表行列顺序建立 cell ID 和色标范围，缺失用独立底纹。箱线图核对分位定义、须线与异常值规则，资料不足时不猜。多面板保留 panel 前缀、单独刻度与图例映射。用工作区脚本绘制，保存源配置、映射与脚本，保持文字可编辑。以 bindings.py 检查关键对象，必要时按图型另写逆变换。出图后检查 SVG、PNG、PDF 是否同步。

report.json 为对象。以下键按实际填入。run.py 会自动构建常规报告，可在适配文件名或合同结构时参照 /app/work/report.json。

- kind 为 drawing。files 是角色到输出目录相对文件名的字典，含 svg、pdf、png、实际审计和来源记录。不能列入不存在的文件。
- fields 对应原 output_contract，用实际路径、结果或嵌套对象。保留原 case_id。summary 给出主结果，sources 列来源文件、版本及定位，evidence 逐项联系图元、字段和行号。
- change_record 记录操作、前后版本、来源和保留项。visual_review 为真实复查记录。uncertainty 和 issues 为数组，未解决或未完成的要求必须写入 issues。finish.py 重开文件并整合，完成后再查合同类型、状态和路径。

## 证据边界

chart-audit.json 保存源文件 SHA-256、原始值、出图参数和物理坐标。svgcheck 从当前绘图库的最终 SVG 读回柱边、点位与区间，与布局后轴变换所得的预期坐标独立对照。此检查能发现 ID 正确但图形偏移的错误，无法判断论文里的统计选择是否合理或轴语义是否读对。revision.json 对比同一数据版本的两份配置。仅能凭同条件实际记录报告耗时与返工次数。
