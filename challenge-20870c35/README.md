# 面向指定听众的汇报编排与排练

让论证顺序服务于目标听众。每页有一句带走的信息、必要证据、讲稿、转场和时长。排练时间轴将总秒数和页码锁定，问答须能指回证据。

独立工具包 1.0。建议 Python 3.10 以上，依赖来自 PyPI。缺少依赖且环境允许时运行 `python3 -m pip install -r requirements.txt`。幻灯片渲染需可执行的 LibreOffice，或从同一文件实际导出的 PDF。 仅用于非敏感材料。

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
