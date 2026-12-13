# 一页呈现研究问题、方法、结果与结论

3.0 版。面向 Agent 的离线 Python 工具，读取实际材料、编制一页可编辑 SVG，返回 PNG、PDF 与证据记录。布局和出图可自动执行，科学解释、证据取舍与成品目检由使用者完成。

## 依赖

建议使用 Python 3.10 以上。依赖为 PyPI 的 lxml、Pillow 与 PyMuPDF，版本范围见 requirements.txt。有安装条件时运行 `python3 -m pip install -r requirements.txt`。优先用可选 CairoSVG 和系统 Cairo，否则用 PyMuPDF 转换矢量图。系统提供字体。按实际环境使用有授权、能覆盖目标字符集的字体，中文可选 Noto Sans CJK SC。未嵌入的字体须在交付前确认可替换性与投稿要求。

## 教学示范

在包根目录使用空的 demo 目录。下面的检索用时、文本与编辑请求均为虚构演示，不是正式案例。

```sh
python3 -B scripts/onepage.py examples/comparison.json --case examples/case.json --out demo/first --work demo/w1
python3 -B examples/revise.py demo
python3 -B scripts/onepage.py demo/edit-input/edit.json --case demo/edit-input/case.json --out demo/revised --work demo/w2
python3 -B scripts/onepage.py examples/links.json --case examples/case.json --out demo/relations --work demo/w3
```

第一步生成 figure.svg、figure.pdf、figure.png、thumbnail.png、figure.audit.json、source-map.json、bindings.json、figure-plan.json、revision.json 与 result.json。12 和 8 分钟取自 timings.csv。条长按同一零点线性映射，组名与色样同排，旁列原值。回读保存后的条长，按实际零点与比例反算数值，容许画布坐标的四位小数舍入。原始数值与表格用 Decimal 比较。

第二、三步给初稿留存只读副本，仅改 measure 文本。应有一个文本差异，其他图元无变化，before.svg 与首稿字节一致。第四步把同一份材料画成两条无因果方向的关联。现实任务若不支持关系，省略该关系并记录原因。量纲、实体或精度不确定时不要凑齐面板。

## 其他路径与维护

- [SKILL.md](SKILL.md) 解释完整输入与判断流程。[DELIVERY.md](DELIVERY.md) 说明如何审核自定义图稿和补充结果字段。切换稿件版本时另建工作与输出目录。
- `python3 -B scripts/panels.py examples/panels.json demo/panels` 生成分面板的基础 SVG。用途是容纳 1–3 组量纲不同或只有文本发现的结果，须继续做来源和实物检查。
- `python3 -B scripts/summary.py examples/summary.json demo/pair` 仅用于同单位双读数和差值。用 `python3 -B examples/verify.py` 验证填反的差值和缺失依据会被标记。
- 脚本只对显式来源、清单和支持的图型作核对。复杂 CSS、合并变换、带图片的比例标尺、CMYK 与非标准字体需要独立核验。维护时对同一材料比较渲染、图元位置与修改范围，不能用文件字节相同推断科学准确性。

## 关系图必须先读来源再定方向
图中有关系时，先在计划旁独立记录 relation-ledger.json，或在 relation_ledger 指定输入根内已有的依据表。每条写 id、ref、from、to、kind、label、basis。示例见 examples/relation-ledger.json。引用实际方向和极性的原句或原始图号，检查否定词与所指对象。不得从绘制结果、bindings 或图元顺序反填。关系未决时保留无向表述并记录原因。只有数值比较时无需该表。
核对导出的 direction-audit.json。directed 箭头指向 to，inhibit 的横挡落在 to，association 不得带箭头。按终稿实体坐标复核，允许镜像布局。默认使用 link-1、link-1-left、link-1-right 和 link-1-verb 等原生 ID。源图可指定 left_id、right_id 对应实体标签。仅覆盖此处约定的水平复合路径。复杂曲线、CSS、非原生端符或无法定位的关系需回到源图逐边审查并记录未验证项，不能转换成位图规避。核对源图散列、图例、实际 PDF 及缩略图。示例回归运行 python3 examples/directions_test.py。
