---
name: academic-pptx-editor
description: Use when building an academic PPTX from a paper or selectively editing an existing deck, requiring precise per-shape before/after deltas, untouched facts retained, chart identity preserved, template checks passing, and slide-specific spoken transitions
---

## 本题调用顺序

只改已指定的文字和备注，跟踪原稿中保留的图片、图表与对象标识。脚本不自动改写复杂富文本或重建原生图表，需按任务采用保留格式的局部编辑并记录差异。

先读 DELIVERY.md，在实际安装目录运行命令，按 /input/case.json 与 /input/task.md 的明确约束调整文件名和参数。示例数据不可替代实际输入。
每次 build 后用 scripts/compare.py 对照输入。读取 PDF 时可先用 scripts/locate.py 定位来源与提取面板。

# 学术 PPTX 生成与编辑

## 适用与边界
把一篇论文或研究材料组织成结构清楚、证据可追溯、模板合规、导出版式不塌的学术汇报。适用于组会、开题、中期、答辩的页面生成与局部编辑。不负责论文精读、文献综述、绘图算法与 PPT 软件本身开发。案例内容限非敏感的科研材料，不涉及生物或危险应用。

## 输入与输出
- 输入：`/input/case.json`、`/input/task.md`；工作目录 `/app/work`。
- 输出：`/app/output/result.json`，必须含 `case_id` 与原始 `output_contract`，以及 `evidence`、`uncertainty`、`changes` 字段。
- 复盘材料：源文件、逐页 diff、运行日志与版本记录，支持他人独立复跑。

## 核心工作流（`/skills/weekly-skill`）
1. 读 `DELIVERY.md`，确认 build CLI 与字段含义，不臆造接口。
2. 运行 `scripts/deck.py inspect file.pptx` 摸清母版、版式、占位符与现有形状名。
3. 生成 `/app/work/plan.json`，再执行 `scripts/deck.py build /app/work/plan.json /app/output`。
4. 运行 `scripts/proof.py /app/output/talk.pptx /app/output` 渲染真实成品，逐页目视检查。
5. 运行 `scripts/finish.py /input/case.json /app/work/report.json /app/output` 汇总 `result.json`。

仅编辑原稿时，先在 Skill 目录运行 `python3 scripts/deck.py inspect /input/source.pptx`，抄录每页的真实形状名与对象 ID。同页重名或仅 id 不同时不要按顺序猜测，逐个核对后再写入 patch，仍无法确认就记入 uncertainty。完成后运行 `python3 scripts/compare.py /app/work/plan.json /app/output`，comparison.json 应无 outside patch 与 notes changed，theme 摘要不变，未点名图片、图表和对象摘要一致；发现差异应回退并修正 plan，不得重建整页或另存新 deck 来规避。仅在需要修改备注时显式提供完整讲稿，未要求修改时省略 notes 并复核原备注。

## plan.json 要点
- `mode`：`new` / `edit` / `adapt`；公共字段 `template`、`source`、`seconds`、`count`、`slides`。
- 每页：`layout`（版式索引，零基）、`title`、`body`（列表）、`figure`、`caption`、`source_slide`（一基）、`notes`、`seconds`、`evidence`（列表）、`limit`。
- 局部编辑用 `patch`，键为**真实形状名**，不得猜测。

## 精确编辑要求
- **每处修改给出前/后增量**：指明形状名、旧值、新值、修改原因，做到可复核、可回退。
- **保留未触碰事实**：未点名的数字、引用编号、符号一律不动，与原文逐字一致，不按印象取整。
- **图表身份校验**：确认图号、图注、单位与引用对应关系；位图无法取数时如实标注，禁止凭空生成曲线或占位图。
- **模板检查**：不改母版、字体层级、配色与页脚；改动后重跑导出，排查字体替换、文字溢出、图片裁切。
- **逐页口播过渡**：每页 `notes` 写明承接上一页、引出下一页的过渡句，而非复述要点。

## 质量与诚实
每次渲染后目视核对页数、页序、叙事角色、导出一致性；证据写入 `evidence`，不确定项写入 `uncertainty`，改动写入 `changes`。若某步未完成，candid 地部分交付并说明缺口，不补写未运行的结论。

## 排错
缺图、位图不可取数、模板槽位不足、字体缺失、页数超限、导出失败时，先识别再处置并记录；无法解决时降级为引用原图或缩减页数，并在 `uncertainty` 中说明。
