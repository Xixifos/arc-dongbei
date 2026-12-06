#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对 data/keyframe_map.txt（或命令行指定的 sNN）打印弧线检测数字。"""
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import load_config, resolve
from arccheck import metrics, W, H

CFG = load_config()
mp_path = resolve(CFG, "keyframe_map")
wanted = set(sys.argv[1:])
for l in open(mp_path, encoding="utf-8"):
    if not l.strip() or l.startswith("#"):
        continue
    k, p = l.split()
    if wanted and k not in wanted:
        continue
    im = cv2.resize(cv2.imread(p), (W, H), interpolation=cv2.INTER_AREA)
    r = metrics(im)
    if not r:
        print(k, "no edge")
        continue
    m, _ = r
    print(
        k,
        "medAbs=%.0f med=%+.0f crest=%s R=%s inl=%s"
        % (m["median_abs_dev"], m["median_dev"], round(m.get("crest_dev", 999)), round(m.get("R_ratio", 0), 2), round(m.get("inlier") or 0, 2)),
    )
