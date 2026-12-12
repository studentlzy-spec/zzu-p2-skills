# 科研绘图与学术汇报工具集

郑州大学分站第二期的九个独立 Skill。各目录可以单独使用，脚本和说明随包提供。示例均为合成材料。

## 1.1 版使用指引

先读目标目录中的 SKILL.md，按照实际输入选择制作或修订。编辑原稿时保留源文件，使用各目录的 DELIVERY.md 核对交付路径。

绘图工具提供 SVG 变更范围比对与来源反查。图表可指定毫米尺寸和系列样式，图形摘要可使用同量纲比较或独立面板。

演示工具从成稿提取逐页内容和讲稿，对照 PDF 正文和页面尺寸。模板迁移工具支持多母版定位、指定图片迁入和单一内嵌 XLSX 的原生图表迁移。

各目录的 examples/verify.py 可在安装依赖后单独运行。使用合成材料，不读取正式案例。

## 绘图

| 主题 | 使用说明 | 执行与核验 |
|---|---|---|
| [科研示意图生成与编辑](challenge-98e5a474/SKILL.md) | [最小示例](challenge-98e5a474/README.md) | [交付流程](challenge-98e5a474/DELIVERY.md) |
| [科研数据图表生成与编辑 Skill](challenge-1bd90d8a/SKILL.md) | [最小示例](challenge-1bd90d8a/README.md) | [交付流程](challenge-1bd90d8a/DELIVERY.md) |
| [生物机制与通路图绘制 Skill](challenge-83d4f050/SKILL.md) | [最小示例](challenge-83d4f050/README.md) | [交付流程](challenge-83d4f050/DELIVERY.md) |
| [实验装置图与技术路线图](challenge-9034312d/SKILL.md) | [最小示例](challenge-9034312d/README.md) | [交付流程](challenge-9034312d/DELIVERY.md) |
| [制作可编辑的科研图形摘要](graphical-abstract-7030fff2/SKILL.md) | [最小示例](graphical-abstract-7030fff2/README.md) | [交付流程](graphical-abstract-7030fff2/DELIVERY.md) |

## 学术汇报

| 主题 | 使用说明 | 执行与核验 |
|---|---|---|
| [论文转学术 PPT](ppt-c7b80f0d/SKILL.md) | [最小示例](ppt-c7b80f0d/README.md) | [交付流程](ppt-c7b80f0d/DELIVERY.md) |
| [学术 PPT 生成与编辑](ppt-6ad93034/SKILL.md) | [最小示例](ppt-6ad93034/README.md) | [交付流程](ppt-6ad93034/DELIVERY.md) |
| [按听众与时长组织学术汇报的 Skill](challenge-20870c35/SKILL.md) | [最小示例](challenge-20870c35/README.md) | [交付流程](challenge-20870c35/DELIVERY.md) |
| [学术 PPT 模板与格式适配](ppt-710fbc72/SKILL.md) | [最小示例](ppt-710fbc72/README.md) | [交付流程](ppt-710fbc72/DELIVERY.md) |

## 复用与限制

各目录根部的 requirements.txt 列出 Python 依赖。使用前核对原始资料、任务约束和实际环境，运行后打开源文件与渲染件。图表、示意图与演示文稿各自保留来源和修改记录。概念图工具只做已给定非敏感内容的布局和导出检查。

本地检查覆盖真实文件的生成与重开、源文件保留、无效输入、导出几何、页级修改和字段缺失。合成样例仅用于检查接口，不代表官方评测成绩。
