---
name: ppt-template-adapt
description: Use when adapting a source presentation into a provided real PPT template while preserving its master, layouts and placeholders
---

## 本题调用顺序

从真实模板开始，按源页和目标页建立对应。检查布局、母版、主题、信息丢失和缺省占位符。复杂图表应保留编辑对象，不能以整页截图代替。

先读 DELIVERY.md，在实际安装目录运行命令，按 /input/case.json 与 /input/task.md 的明确约束调整文件名和参数。示例数据不可替代实际输入。
每次 build 后用 scripts/compare.py 对照输入。读取 PDF 时可先用 scripts/locate.py 定位来源与提取面板。

# 模板适配：把源演示迁移进真实 PPT 模板

## 目标
把源演示逐页迁移到给定模板的真实母版、版式与占位符之中，保持继承关系可查，交付可继续编辑的 pptx 及渲染件。先读 DELIVERY.md，再严格按其说明实际运行脚本，不得凭想象构造或编造接口。

## 工作流
1. 读 /input/task.md 与 /input/case.json，确认模板、源文件、页数、主题字体与约束，先对齐任务边界。
2. 运行 `python3 scripts/deck.py inspect <template.pptx>`，查看母版、版式、占位符与真实形状名。
3. 建立每张源页到目标页的映射：layout（零基）、title、body 列表、figure、caption、source_slide（一基）、notes、evidence；同时显式记录被省略的源页及理由，并逐张检查源元素是图片还是图表。
4. 写 /app/work/plan.json，mode 用 adapt，填写 template、source、seconds、count、slides 等字段；用 deviation 记录迁移偏差。patch 仅在 edit 模式适用。
5. 运行 `python3 scripts/deck.py build /app/work/plan.json /app/output` 生成演示文件。
6. 运行 `python3 scripts/proof.py /app/output/talk.pptx /app/output` 渲染实际文件，逐页目视核对溢出、等比缩放、图号引用与字体；再重开文件确认版式迁移仍然生效。
7. 运行 `python3 scripts/finish.py /input/case.json /app/work/report.json /app/output` 汇总 /app/output/result.json，写入 case_id 与原始 output_contract 的字段，以及 evidence、uncertainty、changes。

## 校验与偏差处理
build 后在 Skill 目录运行 `python3 scripts/compare.py /app/work/plan.json /app/output`，输出首词为 ok 或 partial。它核对主题字节、画布尺寸、页数与每页 master/layout 部件路径及形状增量；adapt 用 plan 的零基 layout 对应模板第一组母版，若报 master/layout differs，须核实是否误选其他母版并改回真实索引。源图缺失会计入 lost image(s)，应补 figure 路径或在对应页写 deviation 说明原因，不可改标题蒙混。原生图表丢失同样以 deviation 记录，并确认可编辑对象未被截图替代。非预期 shape_delta 要逐项查明是迁移还是误改，未解释的差异不得放行。patch 仅用于 edit，adapt 不写 patch。脚本只查顶层属性，组合、动画与格式仍须目视复核。

## 规则
- 只处理常规非敏感内容。
- 字号调整须成可解释的阶梯，禁止把字压到不可读来硬塞。
- 图表按容器等比缩放，保留坐标轴、图例与编号引用，位图与矢量混排须分别处置。
- 母版与版式必须真实继承；占位符缺失、字体缺失要记录替代方案。
- 逐页保留源材料定位，导出与 pptx 渲染须一致。
- 完成后重开并复查；若未完成，如实标注 partial 与缺失原因，不粉饰结果。

## 交付
- 可打开的 pptx 与渲染件、plan.json、逐页偏差与省略记录。
- result.json 字段完整、证据可复核，他人能按记录独立复跑并逐页核对。
