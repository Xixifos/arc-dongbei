#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""读取关键帧（data/keyframe_map.txt），检测弧线，必要时做相似变换校正，写出对位后的 PNG。

map 文件每行：s01 path/to/generated.png
用法：
  python scripts/build_keyframes.py
"""
import json
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import load_config, load_shots, resolve, ensure_dir
from arccheck import metrics, align, W, H, accepted

CFG = load_config()
shots = {s["no"]: s["name"] for s in load_shots(CFG)["shots"]}
SKIP = CFG["arc"].get("skip_align", {})
mp_path = resolve(CFG, "keyframe_map")
if not mp_path.exists():
    sys.exit(f"找不到 {mp_path}。每行格式：s01 path/to/generated.png")
mp = dict(l.split() for l in open(mp_path, encoding="utf-8") if l.strip() and not l.startswith("#"))
outdir = ensure_dir(resolve(CFG, "keyframes_dir"))
rep = {}
for k in sorted(mp):
    n = int(k[1:])
    im = cv2.resize(cv2.imread(mp[k]), (W, H), interpolation=cv2.INTER_AREA)
    r = metrics(im)
    m0 = r[0]
    act = "原图通过"
    out = im
    if accepted(m0, CFG):
        pass
    elif k in SKIP:
        act = "跳过校正:" + SKIP[k]
    elif "fit_R" in m0:
        al, kk, tx, ty = align(im, m0)
        m1 = metrics(al)[0]
        if m1["median_abs_dev"] < m0["median_abs_dev"] - 5:
            out = al
            act = f"缩放平移校正 k={kk:.2f} dx={tx:.0f} dy={ty:.0f}"
        else:
            act = "校正无改善,保留原图(需人工复核)"
    fin = metrics(out)[0]
    name = shots.get(n, k)
    cv2.imwrite(str(outdir / f"{k}_{name}.png"), out)
    rep[k] = dict(name=name, before=m0, after=fin, action=act, pass_after=bool(accepted(fin, CFG)))
    print(
        k, name,
        "before medAbs=%.0f crest=%.0f | after medAbs=%.0f crest=%.0f R=%.2f |"
        % (m0["median_abs_dev"], m0.get("crest_dev", 0), fin["median_abs_dev"], fin.get("crest_dev", 0), fin.get("R_ratio", 0)),
        act,
    )
dest = CFG["_root"] / "work" / "arc_report.json"
dest.parent.mkdir(parents=True, exist_ok=True)
dest.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
print("wrote", dest)
