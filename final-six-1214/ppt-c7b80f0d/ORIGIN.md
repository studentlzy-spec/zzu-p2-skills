# 来源与修订

以[先前公开的同题实现](https://github.com/studenttyh-spec/my-latex/tree/9ca4231720b05bf5ac2b14264c92e568d6583cc1/bohrium-zzu-p2/ppt-c7b80f0d)为基础。保留原有通用流程，修订内容和使用边界如下。

对指定论文和目标模板，优先走下面的一次构建和导出复核。先读工单和论文全文，确认听众、时限和页数，检查实际模板。按 `examples/prepare_demo.py` 中 pages 的结构另写 /app/work/plan.json。每页安排一个听众要记住的主张，把关键比较、对照条件和结果放在同一视野。讲稿补充理由、限制和过渡，不能只重复标题。

- 顶层填写 audience、seconds、slide_count、pages。各页使用 title、bullets、notes、seconds、evidence。master_index、layout_index 从 0 起，slots 使用真实占位符 idx。不要按形状序号猜槽位。
- evidence 包含 claim、source、从 1 起的物理 pdf_page 和本页可匹配的 quote。values 逐项列原文数值和单位，另在讲稿解释派生量的算式。取原图用 clip 的 PDF 点坐标 [左,上,右,下]，保留比例尺和图注。可编辑原生表格用 table.headers 与 table.rows，must_show 列出导出后必须出现的文字。不得把相关性改写成因果。
- 从 Skill 目录运行，替换为实际路径。若缺少 LibreOffice，将 `run` 换为 `build`，另用可用渲染器从这份 PPTX 导出 PDF，再用同一参数执行 `verify` 并追加 `--pdf 实际路径`。未完成渲染时保留 partial。

```sh
python3 -B scripts/compose.py run --case /input/case.json --paper /input/artifacts/paper.pdf --template /input/artifacts/target-template.pptx --spec /app/work/plan.json --work /app/work/build --out /app/output
```

核对 map.json、每页 PNG、原生备注和 result.json。图表中小字、单位、图例与剪裁边缘要放大看。例外逐个修复。其他材料提取、模板检查与单步处理见下文 ppt_kit.py。

## 合成样例复核

运行 `python3 -B examples/prepare_demo.py /tmp/deck-demo` 生成合成材料。将上述命令的 case、paper、template、spec 分别改为该目录的 case.json、paper.pdf、target.pptx、spec.json，另选可写的 work 和 out。检查四页共 120 秒、第二页可编辑表、第三页原文裁图，以及末页未测准确率的限定。
