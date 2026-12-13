# 从同一份研究材料做出两种汇报

3.0 版。适用于有具体听众、时长、模板、研究材料和答问需求的报告。需要真实证据，不能代替对论文的科学判读。Python 3.10+，使用 PyPI 的 python-pptx、PyMuPDF、openpyxl、lxml 与 Pillow，详见 requirements.txt。渲染用本地 LibreOffice / soffice 或出自当前演示文稿的同版 PDF。字体由系统与模板提供，使用前检查替代与许可。离线可用。

## 可运行的最小演示

在本包根目录运行，使用独立工作目录。依赖未安装且环境允许时先执行 `python3 -m pip install -r requirements.txt`。以下文件全为合成教学材料。

```sh
python3 -B examples/two_talks.py demo
python3 -B scripts/talk.py run demo/seminar.json --case demo/case.json --work demo/w1 --out demo/teaching
python3 -B scripts/talk.py run demo/decision.json --case demo/case.json --work demo/w2 --out demo/decision
```

教学例使用 python-pptx 附带的基础模板。真实案例请用指定母版及起始稿。缺少自动渲染器时可先用 build 生成 talk.pptx，以已有 Office 软件导出 PDF 后把 run 改为 verify，附加 --pdf 加实际路径。查看所有页面和备注。示例结果应包括原生演示文件、PDF、每页 PNG、story.json、speaker-cues.md、pages.json、rehearsal.json、comparison.json、render-audit.json 和 result.json。

| 教学例 | 讲述顺序 | 时间 |
|---|---|---|
| 研究方法学习者 | 配对设计、两组读数、外推限制 | 3 页主讲 67 秒，问答 15 秒 |
| 需要做决策的人 | 先说差距，再说为什么不足以更换流程 | 2 页主讲 45 秒，问答 15 秒 |

两版由同一记录构造。讲者视图中的问答及证据应从第 2、3 页随内容移到第 1、2 页。内嵌工作簿保留 8 与 6 两个值，单位为分钟。此处所列秒数是预算。可用 `python3 -B examples/verify.py` 回归旧版两页计划的问答绑定。

## 实际接入

按 [SKILL.md](SKILL.md) 读取原始材料、模板约束与听众要求。另见 [DELIVERY.md](DELIVERY.md) 的低层命令。用 talk.py read 读取 PDF 索引，用 deck.py inspect 读原始版式。复杂多图、动画、宏、字体及曲线图需另行核验。更新后在同一份材料上比对实际页面、备注、时序与版式，不用文件存在代替证据。

## 按页核对证据强度
先根据研究设计独立填写 strength 和 limit。对观察记录区分观察差值、相关性、因果、统计显著和跨群体外推。用听众能听懂的话说清比较对象、测量条件和不能回答的问题。时长紧时把次要证据转入备答，保留主结论的限制。
核对 story.json 每页的 claim_review。检查标题、正文、讲稿、takeaway 和备答是否比来源更强。对标出的词先回到原文，证据不足就收窄说法，再从计划重建。确有直接证据时在该页 support 下用 cause、scope 或 significance 记录 quote（与本页来源逐字对应）、rationale（设计何以支持）和 scope（适用条件）。只有描述性证据的页不能凭数字一致改为因果或普遍结论。关键词仅作复核提示，会有漏检和误报。即使通过仍需逐条确认否定语境、转引归属、控制组、替代解释和图例单位。
