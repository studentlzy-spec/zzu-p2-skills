---
name: editable-relationship-schematic
description: Use when generating or repairing a native editable SVG relationship schematic so entities, connectors, order and labels stay traceable, checkable and correctly rendered
---

## 本题调用顺序

图元之间的方向、空间顺序和尺度要分别验证。材料没有给出尺寸时，写清非按比例绘制。对每条边记录端点、线型、依据和实际路径。

先读 DELIVERY.md，在实际安装目录运行命令，按 /input/case.json 与 /input/task.md 的明确约束调整文件名和参数。示例数据不可替代实际输入。
已有 SVG 时先冻结原件并记录指定变更。只有在允许新画且提供了拓扑时，才可用 scripts/scene.py 读取明确布局。

# 可编辑关系示意图

## 适用与边界
当任务要求交付“科研关系示意图”，且成品必须是含真实文本、分组与 ID 的原生可编辑 SVG 时使用。不要用位图、截图或纯路径描摹文字替代可编辑元素。只处理有来源的非敏感科研示意关系。

## 工作流
1. 先读 /input/task.md 与 /input/case.json，在 /app/work 写出实体—关系清单：列出每个实体、关系方向（上下游、包含、并列）、连线类型与每个标签的来源出处。
2. 做尺度与拓扑决策：若材料只给数量级或相对大小，用相对尺度并在图中注明；若给出精确坐标或比例，则用精确尺度。明确写下选择理由，切勿把拓扑关系（谁连谁）误判成尺度差异。
3. 逐项自检三类关系：数量是否与来源完全一致；相对位置与排列顺序（左到右、上到下）是否符合因果或时序；每条连接线的起止 ID、箭头方向与端点吸附是否正确，不得悬空、重复或交叉误连。
4. 从零绘制原生可编辑 SVG，文字用真实 text 元素，每个元素带 id 并用 g 分组。若是编辑已有源图，只修改被要求改动的标签或属性；未被要求编辑的标签必须原样保留。
5. 冻结编辑前的 SVG 作为 before，产出编辑后的 after，做差异对照：先列出“应当出现的差异”，再确认实际改动恰好覆盖这些差异，且没有额外改动。两份都留档。

## 交付与验证
先读 DELIVERY.md，并按其命令实际运行，不要凭记忆调用。
- 当中间节点矩形遮挡连线、route 返回空并写入 "Route manually" 时：先把两侧端点间距加大或将中间 box 上下错开至少 40 px，重跑 python3 scripts/scene.py /app/work/scene.json /app/work/draft；仍无解时在 scene.json 中显式给定 src/dst 与 box 坐标令其绕行，或按原图坐标直接编辑 SVG 折线，禁止悬空或穿框。确认 scene-audit.json 无 issues 后，用全新目录导出，避免覆盖旧产物：python3 scripts/deliver.py /app/work/draft/scene.svg /app/output/v2 --stem figure --dpi 300。
- scripts/deliver.py /app/work/input.svg /app/output --stem figure --dpi 300 [--edits edits.json]，其中 edits JSON 为列表，每项形如 {id, text 或 attrs}，用于按 ID 精确改写文字或属性，生成可编辑 SVG 与导出件。
- scripts/finish.py 生成 result.json。
result.json 必须含 case_id、original output_contract，以及 evidence（来源与版本追踪）、uncertainty（尺度或拓扑取舍、来源缺失时的处理）和 changes（本次改动清单）。
渲染后必须肉眼核对图稿：文字不溢出、连线不交叉误连、图例与数据一致；若未跑完流程，请如实写明部分完成。
