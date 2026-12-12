# 面向指定听众的汇报编排与排练

让论证顺序服务于目标听众。每页有一句带走的信息、必要证据、讲稿、转场和时长。排练时间轴将总秒数和页码锁定，问答须能指回证据。

独立工具包 1.1。建议 Python 3.10 以上，依赖来自 PyPI。缺少依赖且环境允许时运行 `python3 -m pip install -r requirements.txt`。幻灯片渲染需可执行的 LibreOffice，或从同一文件实际导出的 PDF。 仅用于非敏感材料。

## 最小调用

下列命令在本目录和全新的 demo 目录下运行，示例是合成数据。

```sh
python3 scripts/rehearse.py examples/plan.json demo/out
python3 scripts/deck.py build examples/plan.json demo/out
python3 scripts/compare.py examples/plan.json demo/out
python3 scripts/proof.py demo/out/talk.pptx demo/out
```

示例从无模板的合成计划生成两页 talk.pptx 和审计记录。真实渲染成功后得到 talk.pdf 和逐页 PNG。

## 接入实际任务

读 SKILL.md、DELIVERY.md。仅依据实际输入和目标格式，替换示例参数。审计文件会记录程序能够检查的部分，原始数据、语义和科学结论需独立复核。输入不符时先核对路径、列或对象名、单位和图层，缺依赖时保留可编辑成果并明示限制。若需维护，改动后重新运行同一示例并比较导出与审计文件。

## 1.1 复测 · 在演讲者视图复核证据

`rehearse.py` 按总秒数和页码核对，`deck.py build` 将计划写入备注。逐页试讲时对照 `rehearsal.json` 中的时间线。这个预算不代表真实语速。

在本目录运行 `python3 examples/verify.py`。它在临时目录生成合成输入，调用实际脚本并重开产物。退出码 0 且末行出现 PASS 表示样例通过。此命令仅供维护与自检。

两页共 60 秒，同一份计划的第 2 页有一组问答。旧版备注缺少转场、结论和问答。重开新版 PPTX 后，问题、回答和出处只出现在第 2 页，结论和转场也在该页。删除引用或用第 20 页替代第 2 页都会触发复核。

比较对象为本工具的 1.0 与 1.1 版，无法据此推算正式案例或基础 Agent 的得分。

## 在实际材料上复用

在 build 后执行 `python3 scripts/rehearse.py examples/plan.json demo/out`，再执行 `python3 scripts/pages.py examples/plan.json demo/out`。从时间线跳到对应页，检查结论、过渡和追问所指的原文。
