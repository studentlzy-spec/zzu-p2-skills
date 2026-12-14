# 来源与修订

以[先前公开的同题实现](https://github.com/studentlzy-spec/zzu-p2-skills/tree/b03fcd8f7444af2b4dff8983a8e8c7d16a062797/ppt-710fbc72)为基础。保留原有通用流程，修订内容和使用边界如下。

有起始稿的整册迁移先运行 `python3 -B scripts/media_inventory.py /input/artifacts/starting-deck.pptx`，以实际路径为准。把图号、标题和图例与页面上的图像逐一对上。把已确认的 selector 字段直接写入 plan.slides 对应页，source_slide 从 1 起，source_picture_id 为当地页的原始整数形状 ID。多图必须先确定具体目标，页码和形状 ID 不可互换。

源图有裁剪时按可见区域比例适配槽位，保留源像素、四侧裁剪、旋转、翻转及替代文字。切勿重新显示被裁掉的其他面板。检查迁移前后图像摘要、裁剪参数和实际 PDF。遇到平铺、负裁剪或非矩形遮罩先单独核对，未保真就写明缺口。原生图表使用 source_chart_id，禁止拿同页的缩略图替换。对模板固有页眉、页码和页脚逐页对齐复核。

## 合成样例复核

在合成的四页目标稿上，第二页原图左侧裁去 50%。重开文档检查裁剪比例和图像字节，再看 PowerPoint 导出的第二页，只有右半面板可见。用 media_inventory.py 对照生成前后形状，检查实际可见内容。
