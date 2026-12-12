---
name: traceable-route-drawing
description: Use when a non-sensitive scientific workflow needs a technical route or apparatus diagram with traceable parts, clear arrows, and an editable SVG source
---

## 本题调用顺序

按图核对每个端口的入线、出线与终点，区分逻辑依赖和实体连线。若同类部件有多个，逐个编号。源图优先，局部修改要有前后对照。

先读 DELIVERY.md，在实际安装目录运行命令，按 /input/case.json 与 /input/task.md 的明确约束调整文件名和参数。示例数据不可替代实际输入。
已有 SVG 时先冻结原件并记录指定变更。只有在允许新画且提供了拓扑时，才可用 scripts/scene.py 读取明确布局。

# 技术路线与装置图（中性办公示例）

本 Skill 位于 `/skills/weekly-skill`，处理有材料依据的非敏感装置图和技术路线：把工位/设备清单与流程说明画成技术路线图或装置示意图。内容保持中性，不涉及生物、危险品或敏感应用；安全与危害判定明确不在范围内，遇到此类要求应说明超出范围。

## 输入与中间表示
读取 `/input/case.json` 与 `/input/task.md`，中间文件放在 `/app/work`。先建结构化清单：部件名称、数量（同类多件逐一编号）、端口/接口、连接关系、步骤编号、并行支路与汇合点、图面边界、比例与单位。必须区分两类箭头：逻辑路线箭头表示阶段先后与依赖，真实硬件连线表示管路/线缆；两者用不同线型或图例区分，不可混用，也不得凭空补齐未写明的连接。比例尺和单位以任务为准，缺失时标注“未给定”，不要猜测数值。

## 绘图流程
1. 抽取“实体—连接—步骤”表，逐条对照正文并记录来源，作为后续 evidence。
2. 在 `/app/work` 生成原生可编辑 SVG（真实 `<text>`、`<g>` 与稳定 ID），或从实际源文件编辑；不栅格化、不描图、不使用预置答案。
3. 先交付初版并保存。用户要求修改时只改请求范围，记录被改图元的 id，其余保持原样，便于对照初始图与修改差异。
4. 动手前先读 `DELIVERY.md`，按其命令真实执行：
   `python3 scripts/deliver.py /app/work/input.svg /app/output --stem figure --dpi 300`
   需要局部调整时追加 `--edits edits.json`，格式为 `[{"id": "...", "text": "..."}]` 或 `[{"id": "...", "attrs": {...}}]`。
5. 运行 `scripts/finish.py /input/case.json /app/work/report.json /app/output` 生成 `/app/output/result.json`，保留 `case_id` 与原 `output_contract`，写入 `evidence`（图元与来源对应）、`uncertainty`（歧义、缺失参数）与 `changes`（本次修改范围）。仅依赖 `DELIVERY.md` 列出的脚本，不假设其他辅助名称。
6. 矩形布局按四侧端口自动寻路：为每个节点写稳定 id、label、box 与 ref，为每条边写 id、src、dst、kind、ref；kind 仅用 plain/arrow/stop/dashed，其语义须在 legend 由来源定义，端口落在边框中点，折线绕开其它矩形。并行支路各自成边连到对应实体装置，逻辑箭头与实体连线不混用。运行 `python3 scripts/scene.py /app/work/scene.json /app/work/draft`，生成 scene.svg 与 scene-audit.json，逐条核对 issues。出现无路、回环、拥挤或端口须精确对齐时，回退显式 SVG：按原图坐标编辑后再运行 deliver.py 导出。

## 自检与交付
打开导出图人工目检：中文是否正常显示、文字是否溢出、箭头是否断头或反向、并行支路与边界是否闭合、编号是否与正文一致、图例与图形是否同色。记录实际运行的命令与观察结果；若受条件限制未完成，如实写明“部分完成”及缺口，不虚构证据。
