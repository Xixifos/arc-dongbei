# 视频提示词母版

用对位后的关键帧作为**第一帧**，交给视频生成工具做图生视频。尽量锁定首帧；不要写推、拉、摇、移。工具如果有最短时长（常见是整数秒），就按最短时长生成，再在 `process_shot.py` 里截取开头或加速填进时间槽。

```text
Locked-off camera, no pan, no tilt, no zoom, no push-in. The first frame is already composed; keep the upper silhouette of the subject on the same smooth circular arc. Only local motion: [填入这一镜的动作]. Do not animate the whole image as a Ken Burns zoom or a camera shake. Photorealistic cinematic, no text, no watermark, no new objects entering from outside the established frame.
```

每镜「动作是什么」见 `prompts/motions.md`，直接填进方括号。例如：

- 第 1 镜：冻月缓升、雪雾沿雪脊流动、远处爬犁灯移动
- 第 7 镜：锅盖边蒸汽喷涌、水珠飞溅
- 第 11 镜：马拉爬犁沿雪丘顶奔跑、蹄下扬雪
- 第 24 镜：冰雪大世界穹顶彩光流动变色
- 第 36 镜：行人沿雪埂弧线缓行、冰面倒影随行、雾云缓流
