---
name: diagram-layout-export-qa
description: Use when you need generic layout and export QA for an already specified non-sensitive conceptual mechanism diagram from supplied geometry and labels with source-preserving SVG edits and stable IDs
---

## 本题调用顺序

只对有明确来源、已给定内容的非敏感概念图做版式检查与可逆修订。保留原图的图层、文字、线型、图例和位置记录。不得设计或推导生物过程，不处理实验操作、病原、毒素或高风险材料。

先读 DELIVERY.md，在实际安装目录运行命令，按 /input/case.json 与 /input/task.md 的明确约束调整文件名和参数。示例数据不可替代实际输入。
已有 SVG 时先冻结原件并记录指定变更。只有在允许新画且提供了拓扑时，才可用 scripts/scene.py 读取明确布局。

# 概念机制图版式与导出质检

## 适用场景
当任务要求对“已指定”的非敏感概念机制图做通用版式与导出质检时使用。图中使用已给定的非敏感图元（方块、圆形、箭头、文字标签），结构由人类提供。不得推断机制、补充科学关联、给出湿实验建议，也不得涉及生物示例、病原体或危险内容。所有事实必须由人类提供，缺失即标为不确定。

## 输入与环境
- `/skills/weekly-skill`：领域工作流程说明，先读再动手。
- `/input/case.json`：真实案例，含 `case_id` 与 `output_contract`，契约原样保留、不得改写。
- `/input/task.md`：任务描述与约束。
- `/app/work`：工作目录。
- `/app/output/result.json`：最终结果。

## 工作流程
1. 先读 `DELIVERY.md`，确认命令与脚本接口。
2. 确认 SVG 为原生可编辑：真实 `<text>`、`<g>` 与稳定 `id`，不使用转曲文字或位图替代。
3. 从实际源文件出发做“保留源”编辑：只改指定 `id` 的文本或属性，不动其余结构。
4. 运行 `python3 scripts/deliver.py /app/work/input.svg /app/output --stem figure --dpi 300`；如需编辑追加 `--edits edits.json`，其中是 `{id, text 或 attrs}` 列表。
5. 运行 `scripts/finish.py /input/case.json /app/work/report.json /app/output` 生成 `result.json`。
6. 打开导出图逐项目视检查：文字溢出、对齐、层级、边距、图例与 A/B 标签一致性。

## 视觉差异与物理尺寸复核
1. 先冻结源 SVG，编辑与导出写入独立目录，用同一 `--dpi` 重跑原件和改件，保留两份 SVG、PNG、PDF 与审计 JSON 对照。
2. 重复或缺失的 ID 使 `//*[@id=$x]` 命中多个或零个时，先在原图定位重复 id，仅在工作副本按唯一 id 或坐标修正后再编辑，不改源 id。
3. 嵌套 `<text>` 不整节点替换，只改准确 `tspan` 文本并保留其余 `tspan`；导出只能近似时逐项记录可接受差异，不追求逐像素一致。
4. 物理尺寸按 `width`/`height` 或 `viewBox` 与实际毫米换算，核对 PDF 点值、PNG 像素与 DPI，按 100% 缩放检查间距、边距和裁切。
5. 在 Skill 目录运行 `python3 scripts/deliver.py <源.svg> <输出目录> --stem figure --dpi 300`，有编辑追加 `--edits edits.json`；人工目检后才判 ok 或 partial。

## 交付契约
`result.json` 必须包含：`case_id`、`output_contract` 指定的全部字段、`evidence`（命令、版本、渲染检查要点）、`uncertainty`（人类未提供的事实与风险）、`changes`（逐条列出编辑的 id、属性与理由）。

## 质量与证据
- 字体统一、层级清晰、无重叠遮挡、无裁切。
- 每处编辑都可追溯到源 id，且保留回退依据。
- 未决项如实标注；若未完成，给出坦诚的部分交付说明，不夸大。

## 人工确认
任何事实性内容、机制关系或图形语义，均须由人类确认后再落地；本流程不新增任何科学含义。
