# 来源与修订

以[先前公开的同题实现](https://github.com/studenttyh-spec/my-latex/tree/3af84cdbe594cdaaa0c68898a4f647f01d9e4d30/bohrium-zzu-p2/challenge-83d4f050)为基础。保留原有通用流程，修订内容和使用边界如下。

新建分支图时先按材料逐条登记起点、终点、关系、方向、证据和适用范围。把相同区室的并行支路归在一起。缺少位置约束的图先保留节点输入顺序，运行默认 `scripts/run_case.py`，让 `arrange.py` 对比原顺序与同行重排。检查 `compliance_checks.geometry.layout_selection` 的 tested 和 chosen。先排除缺边、漏标或未解决警告，再比较共线、交叉、弯折和长度。对照导出件逐个辨认箭头、抑制端和虚线所指。

若原图、版面或工单要求固定位置，保留其几何并用 `lock_layout: true`。显式行列或走线也会限制重排。编辑已有 SVG 时沿用对象 ID，只改获准对象。线条过密应手工留出通道，检查新旧关系集合，禁止用合并方向、删除证据或弱化不确定性换取整齐。

## 合成样例复核

运行 `python3 -B scripts/branch_demo.py /tmp/branch-test`。合成的三支关系图在坐标锁定与自动排序下保持相同端点与关系。此例交叉由 1 降至 0，折弯由 8 降至 0。对用户图仍需逐边查验。
