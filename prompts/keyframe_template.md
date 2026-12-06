# 关键帧提示词母版

每一镜只替换「主体是什么、弧长在哪」，不要每镜另起一套构图语言。把 `python scripts/render_arc_template.py` 生成的 `data/templates/arc_dome_ref.png`（圆顶剪影）作为参考图传入图像生成工具。不要用带彩色弧线的参考图，红线偶尔会被画进画面。

画风（本项目）：写实电影感；冬季偏冷蓝阴影 + 暖橘点缀；变形宽银幕感、浅景深、细颗粒。

下面这条英文骨架可直接粘贴。方括号里换成这一镜的内容：

```text
Photorealistic cinematic 16:9 still, anamorphic widescreen feel, shallow depth of field, fine film grain.
Winter Northeast China, cool blue shadows with warm amber accents.

The main subject fills the lower two-thirds of the frame. Its upper silhouette forms one smooth circular arc that meets the left and right frame edges and crests in the upper-middle, matching the curvature and height of the black dome in the placement-guide image. The subject bleeds off the left, right, and bottom edges. The area above the arc (about the top 40% of the frame) stays empty: a clean sky or solid backdrop, no extra objects.

Do not draw any guide outline, overlay, grid, watermark, or text. No logos.

[在这里只替换：这是什么主体、弧长在哪、要点缀的东北细节]

Shot on a cinema camera, natural materials, no illustration, no poster typography.
```

实用经验：

- 明确写 **Do not draw any guide outline / 不要把参考弧线画进画面**。
- 主体必须左右下三边出血，弧才会「顶满」画面，而不是浮在画布中间的一个小半圆。
- 一次出 2～3 张候选，用 `scripts/arccheck.py` 检测挑选。不要在提示词里把半径、圆心坐标写成「必须刚好 1300 像素」——生成工具做不到像素级，对位留给后期。
- 不要在提示词里写水印或署名，署名留给字幕层。
