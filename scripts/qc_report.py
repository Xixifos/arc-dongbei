#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""根据 shots、逐帧弧线结果和每镜动作自检，写出切点表与超阈值汇总。"""
import collections
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import load_config, load_shots, resolve, shot_cut_frames, ensure_dir

CFG = load_config()
F = resolve(CFG, "output_dir")
shots_doc = load_shots(CFG)
shots = shots_doc["shots"]
FPS = shots_doc.get("fps", 24)
cuts = shot_cut_frames(shots_doc)
raw_path = resolve(CFG, "cuts_raw")
raw = json.loads(raw_path.read_text(encoding="utf-8")) if raw_path.exists() else {}
on = np.array(raw.get("onsets", raw.get("onset_times", [])))
beats = np.array(raw.get("beats", []))
snare = np.array(raw.get("snare", []))
SUB = CFG["subtitle"]


def near(t, arr):
    if len(arr) == 0:
        return None
    i = np.argmin(np.abs(arr - t))
    return round(float((t - arr[i]) * 1000))


cards_cfg = SUB["cards"]
card_list = [(c["a"], c["text"]) for c in cards_cfg] + [(SUB["last_card"]["start_frame"], f"{SUB['last_card']['en']} ｜ {SUB['last_card']['zh']}")]
title = SUB["title"]
C = dict(
    fps=FPS,
    total_frames=cuts[-1],
    duration_s=round(cuts[-1] / FPS, 3),
    title=dict(text=f"《{title['text']}》 / {title['text_en']} / {title['credit']}",
               start_frame=title["start_frame"], end_frame=title["end_frame"],
               start_s=round(title["start_frame"] / FPS, 3), end_s=round(title["end_frame"] / FPS, 3)),
    cards=[
        dict(
            text=t, start_frame=f, start_s=round(f / FPS, 3),
            end_frame=(card_list[i + 1][0] if i < len(card_list) - 1 else cuts[-1]),
            d_onset_ms=near(f / FPS, on), d_beat_ms=near(f / FPS, beats), d_snare_ms=near(f / FPS, snare),
        )
        for i, (f, t) in enumerate(card_list)
    ],
    shots=[
        dict(
            no=i + 1, name=shots[i]["name"], start_frame=cuts[i], end_frame=cuts[i + 1],
            start_s=round(cuts[i] / FPS, 3), end_s=round(cuts[i + 1] / FPS, 3),
            frames=cuts[i + 1] - cuts[i],
            d_onset_ms=near(cuts[i] / FPS, on), d_beat_ms=near(cuts[i] / FPS, beats),
            d_snare_ms=near(cuts[i] / FPS, snare),
        )
        for i in range(len(shots))
    ],
    ending=dict(last_shot_frames=[cuts[-2], cuts[-1]], fade_to_black_frames=[SUB["fade"]["start_frame"], SUB["fade"]["end_frame"]]),
)
ensure_dir(F)
(F / "cuts.json").write_text(json.dumps(C, ensure_ascii=False, indent=1), encoding="utf-8")
print("cards", [(c["text"], c["d_onset_ms"], c["d_beat_ms"]) for c in C["cards"]])

arc_path = resolve(CFG, "work_qc") / "per_frame_arc.json"
if not arc_path.exists():
    print("尚无 per_frame_arc.json，先跑 python scripts/qc_full.py")
    sys.exit(0)
r = json.loads(arc_path.read_text(encoding="utf-8"))
acc = CFG["arc"]["accept"]
ab = [x for x in r if x["median_abs_dev"] > acc["tol_median_px"] or abs(x["crest_dev"]) > acc["tol_crest_px"]]
dr = [x for x in r if abs(x["drift_vs_shot_first"]) > 12]
qc = ensure_dir(F / "qc")
(qc / "over_threshold_frames.json").write_text(json.dumps(dict(abs_over=ab, drift_over=dr), indent=0), encoding="utf-8")
mot = {}
qc_dir = resolve(CFG, "work_qc")
for i in range(1, len(shots) + 1):
    qp = qc_dir / f"s{i:02d}.json"
    if not qp.exists():
        continue
    q = json.loads(qp.read_text(encoding="utf-8"))
    mot[i] = dict(
        speed=round(q["speed"], 2), src=q["src_idx"],
        mid_raw=round(q["local_mid"][0], 3), mid_local=round(q["local_mid"][1], 3),
        end_raw=round(q["local_end"][0], 3), end_local=round(q["local_end"][1], 3),
        glob_scale=round(q["local_end"][2]["scale"], 3),
    )
(qc / "motion_check.json").write_text(json.dumps(mot, indent=1), encoding="utf-8")
print("abs", len(ab), "drift", len(dr))
if mot:
    print("motion min end_local", min((v["end_local"], k) for k, v in mot.items()))
    print("scale range", min(v["glob_scale"] for v in mot.values()), max(v["glob_scale"] for v in mot.values()))
