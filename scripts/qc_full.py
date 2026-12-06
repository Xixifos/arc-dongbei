#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对 clips/proc 里已复锁的各镜逐帧测弧线，写出 work/qc/per_frame_arc.json。"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import load_config, load_shots, resolve, shot_cut_frames, ensure_dir
from arccheck import metrics, detect
import assemble as asm

CFG = load_config()
shots_doc = load_shots(CFG)
shots = shots_doc["shots"]
cuts = shot_cut_frames(shots_doc)
FPS = shots_doc.get("fps", 24)
proc = resolve(CFG, "clips_proc")
N = len(shots)


def shot_frames(i):
    cap = cv2.VideoCapture(str(proc / f"s{i+1:02d}.mp4"))
    out = []
    n = cuts[i + 1] - cuts[i]
    last = None
    while len(out) < n:
        ok, f = cap.read()
        f = f if ok else last
        last = f
        out.append(asm.fix_edges(f"s{i+1:02d}", f))
    cap.release()
    return out


def job(i):
    fs = shot_frames(i)
    p0 = detect(fs[0])
    res = []
    for j, f in enumerate(fs):
        r = metrics(f)
        m = r[0] if r else {}
        p = r[1] if r else p0
        rel = float(np.median(p[:, 1] - p0[:, 1]))
        res.append(dict(
            frame=cuts[i] + j, shot=i + 1, t=round((cuts[i] + j) / FPS, 3),
            median_abs_dev=round(m.get("median_abs_dev", -1), 1),
            crest_dev=round(m.get("crest_dev", 0), 1),
            R_ratio=round(m.get("R_ratio", 0), 2),
            drift_vs_shot_first=round(rel, 1),
        ))
    return res


if __name__ == "__main__":
    from multiprocessing import Pool
    workers = min(CFG["process"].get("pool_workers", 6), N)
    with Pool(workers) as p:
        allr = sum(p.map(job, range(N)), [])
    dest = ensure_dir(resolve(CFG, "work_qc")) / "per_frame_arc.json"
    dest.write_text(json.dumps(allr, indent=0), encoding="utf-8")
    out_qc = ensure_dir(resolve(CFG, "output_dir") / "qc")
    (out_qc / "per_frame_arc.json").write_text(json.dumps(allr, indent=0), encoding="utf-8")
    print(len(allr), "frames")
