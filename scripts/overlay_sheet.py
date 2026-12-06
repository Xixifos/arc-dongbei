#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把若干关键帧叠上模板红弧，拼成检查图。

用法：
  python scripts/overlay_sheet.py work/overlay.jpg s01 s07 s10 s28
"""
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import load_config, resolve
from arccheck import draw, W, H

CFG = load_config()
out, keys = sys.argv[1], sys.argv[2:]
mp = dict(l.split() for l in open(resolve(CFG, "keyframe_map"), encoding="utf-8") if l.strip() and not l.startswith("#"))
tiles = []
for k in keys:
    im = cv2.resize(cv2.imread(mp[k]), (W, H), interpolation=cv2.INTER_AREA)
    o = draw(im)
    o = cv2.resize(o, (480, 270), interpolation=cv2.INTER_AREA)
    cv2.putText(o, k, (6, 22), 0, 0.7, (0, 255, 255), 2)
    tiles.append(o)
while len(tiles) % 4:
    tiles.append(np.zeros_like(tiles[0]))
cv2.imwrite(out, np.vstack([np.hstack(tiles[i:i + 4]) for i in range(0, len(tiles), 4)]))
print("wrote", out)
