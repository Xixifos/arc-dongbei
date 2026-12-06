#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按 config 里的圆弧参数生成三张构图参考图（不提交媒体，需要时本地生成）。

  data/templates/arc_dome_ref.png   圆顶剪影（推荐作为图像生成工具的参考图）
  data/templates/arc_guide_ref.png  红弧线（偶尔会被画进画面，不推荐直接喂给生成工具）
  data/templates/arc_mask_band.png  弧线带蒙版，供检测可视化

用法：
  python scripts/render_arc_template.py
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import load_config, resolve, ensure_dir


def main():
    cfg = load_config()
    T = json.loads(resolve(cfg, "arc_template").read_text(encoding="utf-8"))
    W, H, CX, CY, R = T["W"], T["H"], T["cx"], T["cy"], T["R"]
    band = int(T.get("band", cfg["arc"].get("band", 24)))
    xs = np.arange(W)
    ys = (CY - np.sqrt(np.maximum(R ** 2 - (xs - CX) ** 2, 1))).astype(int)

    yy = np.arange(H)[:, None]
    mask = yy >= ys[None, :]
    # 弧下为实心黑圆顶，弧上为浅灰，作为放置引导而不是一条彩色线
    dome = np.full((H, W, 3), 230, np.uint8)
    dome[:] = (230, 226, 226)
    dome[mask] = (14, 12, 12)

    guide = np.full((H, W, 3), 30, np.uint8)
    pts = np.c_[xs, ys].astype(np.int32)
    cv2.polylines(guide, [pts], False, (0, 0, 255), 3, cv2.LINE_AA)

    band_im = np.zeros((H, W), np.uint8)
    for x, y in zip(xs, ys):
        y0, y1 = max(0, y - band // 2), min(H, y + band // 2 + 1)
        band_im[y0:y1, x] = 255

    outdir = ensure_dir(resolve(cfg, "template_dir"))
    cv2.imwrite(str(outdir / "arc_dome_ref.png"), dome)
    cv2.imwrite(str(outdir / "arc_guide_ref.png"), guide)
    cv2.imwrite(str(outdir / "arc_mask_band.png"), band_im)
    print("wrote", outdir)


if __name__ == "__main__":
    main()
