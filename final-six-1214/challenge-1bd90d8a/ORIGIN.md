# 来源与修订

以[先前公开的同题实现](https://github.com/studenttyh-spec/my-latex/tree/7dd0e9b1c564b68513d6d2142feee040c819fdef/bohrium-zzu-p2/challenge-1bd90d8a)为基础。保留原有通用流程，修订内容和使用边界如下。

按 /input/case.json、task.md 和工单逐一确定横纵轴、单位、组别、误差定义、参考线、刻度和输出尺寸。先把源表与物理行绑定，再执行下文 `run-case`。表在输入目录、规格在工作目录时用 `--source-dir` 指向实际数据根目录。已有图的局部修改走 revise 或 SVG 样式编辑路径，并比较前后数值与数据绑定。不要由柱高推算显著性。

比较括号按组内真实横坐标放置，跨过的各组及误差范围都计入避让。检查 `binding.json` 中比较标签的来源行和单位，打开 PNG 及 PDF 查看中间高点、上下误差、顶端标签和图例。显式上界不足就报告冲突。`BAR_BASELINE` 表示柱长缺少零基线，不能擅自改用户的对数轴或截断范围。若允许换图型，用保留原值和尺度的点图。长标题按实际宽度换行，手动指定的刻度角度优先。极小画幅出现布局警告时，按工单允许范围缩短文字或调整画幅再导出。

## 合成样例复核

运行 `python3 -B test_layout.py`。再用 examples 中的 synthetic_comparison.bar.spec.json 导出三种格式，核对两组比较标签和图例。合成折线样例的 source_rows_used 应对应 1 至 5 行。对数柱图应返回 BAR_BASELINE。
