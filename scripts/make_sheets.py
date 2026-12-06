#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把对位后的关键帧拼成联系表和叠弧检查表，写到 work/。"""
import glob
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import load_config, load_shots, resolve, font_path, ensure_dir
from arccheck import draw

CFG = load_config()
fontfile = font_path(CFG, "cjk_bold")
font = ImageFont.truetype(fontfile, 22, index=CFG["subtitle"]["fonts"].get("cjk_index", 0))
shots = load_shots(CFG)["shots"]
rep_path = CFG["_root"] / "work" / "arc_report.json"
rep = json.loads(rep_path.read_text(encoding="utf-8")) if rep_path.exists() else {}
kdir = resolve(CFG, "keyframes_dir")
tw, th, lab = 480, 270, 34


def sheet(kind):
    tiles = []
    for i, s in enumerate(shots, 1):
        fs = glob.glob(str(kdir / f"s{i:02d}_*.png"))
        if not fs:
            raise SystemExit(f"找不到 {kdir}/s{i:02d}_*.png")
        f = fs[0]
        name = Path(f).stem.split("_", 1)[1]
        im = cv2.imread(f)
        if kind == "arc":
            im = draw(im)
        t = cv2.resize(im, (tw, th), interpolation=cv2.INTER_AREA)
        pil = Image.fromarray(cv2.cvtColor(t, cv2.COLOR_BGR2RGB))
        can = Image.new("RGB", (tw, th + lab), "black")
        can.paste(pil, (0, 0))
        d = ImageDraw.Draw(can)
        if kind == "contact":
            d.text((4, th + 3), f"{i:02d} {s['start']:.2f}–{s['end']:.2f}s {name}", font=font, fill=(255, 255, 255))
        else:
            a = rep.get(f"s{i:02d}", {}).get("after", {})
            ok = rep.get(f"s{i:02d}", {}).get("pass_after", False)
            med = a.get("median_abs_dev", -1)
            crest = a.get("crest_dev", 0)
            d.text((4, th + 3), f"{i:02d} 中位{med:.0f}px 顶{crest:+.0f}px" + ("" if ok else " ▲弱"),
                   font=font, fill=(120, 255, 120) if ok else (255, 170, 60))
        tiles.append(np.array(can))
    cols = 6
    rows = (len(tiles) + cols - 1) // cols
    while len(tiles) < rows * cols:
        tiles.append(np.zeros_like(tiles[0]))
    return np.vstack([np.hstack(tiles[r * cols:(r + 1) * cols]) for r in range(rows)])


outdir = ensure_dir(CFG["_root"] / "work")
cv2.imwrite(str(outdir / "contact_sheet.jpg"), cv2.cvtColor(sheet("contact"), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
cv2.imwrite(str(outdir / "arc_check.jpg"), cv2.cvtColor(sheet("arc"), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
print("wrote", outdir / "contact_sheet.jpg", outdir / "arc_check.jpg")
