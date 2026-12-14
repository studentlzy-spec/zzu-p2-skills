# 来源与修订

以[先前公开的同题实现](https://github.com/studenttyh-spec/my-latex/tree/139b8bf6528b1e0de4938134c0ebb10d8a5d71f7/bohrium-zzu-p2/graphical-abstract-7030fff2)为基础。保留原有通用流程，修订内容和使用边界如下。

先分清新制、改图。对有明确主结论和一组同单位可比值的单页摘要，在 Skill 根目录按 `fixtures/story.json` 填写自己的 /app/work/story.json。用 question、method、result、conclusion 各写一句，boundary 写适用条件和未验证部分。references 中每个 ref 对应原始文件、页码或段落及可核验原句。points 只录原文可核的值、组名和引用，统一 unit。无定量比较时省略 points，改写 detail 描述观察。请逐一核实标题中的派生量、分母和比较方向。

`python3 -B scripts/story.py /app/work/story.json --input /input --output /app/output`

检查 diagram.svg 的文字 ID、共同零点、正负方向、量值长度比、证据对应和缩略图可读性。打开同一源导出的 PNG 与 PDF，确认边界条件可读。多分支或需要实体连线的摘要用下文 `scripts/run_case.py`。原 SVG 局部修改应沿用原对象，按 ID 改 tspan，保留行距与未修改对象。对比前后图层、文字、图例和数值。禁止用新模板覆盖原有编辑任务。

## 合成样例复核

在单独临时目录写入合成 case.json，复制 fixtures/synthetic_source.md 为来源，以 fixtures/story.json 调用 story.py。示例两柱的长度比应为 10.0 比 1.5。将第二个值换成原文没有的 19.0 应返回 partial。用 `python3 -B test_multiline.py` 检查多行编辑。
