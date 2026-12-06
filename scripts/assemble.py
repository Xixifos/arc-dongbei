#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""拼接各镜 + 标题 / 词卡，输出无音轨成片，并与混音对上。

用法：
  python scripts/assemble.py
  python scripts/assemble.py path/to/output_dir
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import load_config, load_shots, resolve, ensure_dir, font_path, shot_cut_frames

CFG = load_config()
PROJ = CFG["project"]
SUB = CFG["subtitle"]
W, H = PROJ["width"], PROJ["height"]
FPS = PROJ["fps"]
OUTDIR = Path(sys.argv[1]) if len(sys.argv) > 1 else resolve(CFG, "output_dir")
ensure_dir(OUTDIR)
shots_doc = load_shots(CFG)
shots = shots_doc["shots"]
cuts = shot_cut_frames(shots_doc)
N_SHOTS = len(shots)
EN = font_path(CFG, "en")
CJK = font_path(CFG, "cjk")
CJKB = font_path(CFG, "cjk_bold")
CJK_IDX = SUB["fonts"].get("cjk_index", 0)
CREST = SUB.get("crest_y", 450)
BASELINE = SUB.get("baseline", 438)
CARDS = [dict(c) for c in SUB["cards"]]
LAST = SUB["last_card"]
TITLE = SUB["title"]
FADE = SUB["fade"]
EDGE = CFG.get("edge_fix", {})
FORCE_DARK = set(SUB.get("force_dark_shots", []))


def font(p, s, idx=0):
    return ImageFont.truetype(p, size=float(s) if s >= 1 else 1, index=idx)


def ink_size(text, fo, threshold=80):
    im = Image.new("L", (2000, 500), 0)
    d = ImageDraw.Draw(im)
    d.text((80, 160), text, font=fo, fill=255)
    a = np.array(im)
    ys, xs = np.where(a >= threshold)
    if len(xs) == 0:
        return 0, 0
    return int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)


def size_for_height(text, path, target_h, idx=0, lo=8, hi=400):
    best = None
    for _ in range(20):
        mid = (lo + hi) / 2
        w, h = ink_size(text, font(path, mid, idx))
        best = (abs(h - target_h), mid, w, h) if best is None or abs(h - target_h) < best[0] else best
        if h < target_h:
            lo = mid
        else:
            hi = mid
        if abs(h - target_h) == 0:
            break
    mid = best[1]
    for s in np.linspace(mid - 3, mid + 3, 25):
        if s <= 1:
            continue
        w, h = ink_size(text, font(path, s, idx))
        if abs(h - target_h) < best[0] or (abs(h - target_h) == best[0] and abs(w) > 0):
            best = (abs(h - target_h), s, w, h)
    return best[1], best[2], best[3]


for c in CARDS:
    c["s0"], c["rw0"], c["rh0"] = size_for_height(c["text"], EN, c["h0"])
    c["s1"], c["rw1"], c["rh1"] = size_for_height(c["text"], EN, c["h1"])
    print(f"{c['text']}: font {c['s0']:.2f}->{c['s1']:.2f}  render {c['rw0']}x{c['rh0']} -> {c['rw1']}x{c['rh1']}  target {c['w0']}x{c['h0']} -> {c['w1']}x{c['h1']}")
s_en, rw_en, rh_en = size_for_height(LAST["en"], EN, LAST["en_h"])
s_zh, rw_zh, rh_zh = size_for_height(LAST["zh"], CJK, LAST["zh_h"], idx=CJK_IDX)
print(f"{LAST['en']}: font {s_en:.2f} render {rw_en}x{rh_en} (target h={LAST['en_h']})")
print(f"{LAST['zh']}: font {s_zh:.2f} render {rw_zh}x{rh_zh} (target h={LAST['zh_h']})")


def fix_edges(k, fr):
    m = EDGE.get(k)
    if not m:
        return fr
    fr = fr.copy()
    if m.get("b"):
        b = m["b"]
        z = 4 * b
        fr[H - z:] = cv2.resize(fr[H - z:H - b], (W, z), interpolation=cv2.INTER_CUBIC)
    if m.get("l"):
        l = m["l"]
        z = 4 * l
        fr[:, :z] = cv2.resize(fr[:, l:z], (z, H), interpolation=cv2.INTER_CUBIC)
    if m.get("r"):
        r = m["r"]
        z = 4 * r
        fr[:, W - z:] = cv2.resize(fr[:, W - z:W - r], (z, H), interpolation=cv2.INTER_CUBIC)
    return fr


def shot_of(f):
    for i in range(N_SHOTS):
        if cuts[i] <= f < cuts[i + 1]:
            return i


def text_color(bg_crop):
    lum = cv2.cvtColor(bg_crop, cv2.COLOR_BGR2GRAY).mean()
    return ((40, 40, 44), (255, 255, 255, 90)) if lum > 150 else ((250, 250, 248), (0, 0, 0, 110))


_bgc = {}


def color_for_shot(i, frame):
    if i not in _bgc:
        _bgc[i] = text_color(frame[250:420, 560:1360])
    return _bgc[i]


def draw_anchored(text, fo, colr, shadow, baseline, target_w=None):
    """水平居中，typographic 基线固定在 baseline。若给 target_w，最多水平拉到 1.18 倍。"""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((W // 2, baseline + 3), text, font=fo, fill=shadow, anchor="ms")
    ImageDraw.Draw(lay).text((W // 2, baseline), text, font=fo, fill=colr, anchor="ms")
    sh = sh.filter(ImageFilter.GaussianBlur(5))
    out = Image.alpha_composite(sh, lay)
    if target_w:
        a = np.array(out)
        ys, xs = np.where(a[..., 3] > 20)
        if len(xs) > 10:
            x0, x1 = int(xs.min()), int(xs.max())
            nat = x1 - x0 + 1
            sc = min(target_w / nat, 1.18) if nat else 1.0
            if sc > 1.02:
                band = out.crop((x0, 0, x1 + 1, H))
                neww = int(round(nat * sc))
                band = band.resize((neww, H), Image.Resampling.BICUBIC)
                out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                out.paste(band, (W // 2 - neww // 2, 0), band)
    return out


_LAST_LAYER = None


def last_layer():
    global _LAST_LAYER
    if _LAST_LAYER is None:
        colr = tuple(LAST.get("color", [40, 40, 44]))
        shadow = tuple(LAST.get("shadow", [255, 255, 255, 90]))
        en = draw_anchored(LAST["en"], font(EN, s_en), colr, shadow, LAST["en_baseline"])
        zh = draw_anchored(LAST["zh"], font(CJK, s_zh, CJK_IDX), colr, shadow, LAST["zh_baseline"])
        _LAST_LAYER = Image.alpha_composite(en, zh)
    return _LAST_LAYER


def card_layer(f, frame):
    i = shot_of(f)
    for c in CARDS:
        if c["a"] <= f < c["b"]:
            p = (f - c["a"]) / max(1, c["b"] - c["a"] - 1)
            sz = c["s0"] + (c["s1"] - c["s0"]) * p
            colr, shadow = color_for_shot(i, frame)
            if i in FORCE_DARK:
                colr, shadow = (36, 38, 46), (255, 255, 255, 120)
            tw = c["w0"] + (c["w1"] - c["w0"]) * p
            return draw_anchored(c["text"], font(EN, sz), colr, shadow, BASELINE, target_w=tw)
    if f >= LAST["start_frame"]:
        return last_layer()
    return None


def title_layer(f):
    a, b = TITLE["start_frame"], TITLE["end_frame"]
    if not (a <= f < b):
        return None
    fi = min(1, (f - a) / 10, (b - 1 - f) / 6)
    fi = max(0, fi)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)

    def ctext(y, t, fo, col, spacing=0):
        if spacing:
            ws = [d.textbbox((0, 0), ch, font=fo)[2] for ch in t]
            tw = sum(ws) + spacing * (len(t) - 1)
            x = (W - tw) / 2
            for ch, w in zip(t, ws):
                d.text((x, y), ch, font=fo, fill=col)
                x += w + spacing
        else:
            bb = d.textbbox((0, 0), t, font=fo)
            d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], y), t, font=fo, fill=col)

    al = int(255 * fi)
    ctext(640, TITLE["text"], font(CJKB, TITLE.get("title_size", 104), CJK_IDX), (250, 246, 238, al), spacing=18)
    ctext(790, TITLE["text_en"], font(EN, TITLE.get("en_size", 34)), (232, 226, 214, int(al * 0.9)), spacing=6)
    ctext(850, TITLE["credit"], font(EN, TITLE.get("credit_size", 42)), (255, 178, 102, int(al * 0.95)), spacing=3)
    sh = lay.copy()
    px = np.array(sh)
    px[..., :3] = 0
    px[..., 3] = (px[..., 3] * 0.55).astype(np.uint8)
    sh = Image.fromarray(px).filter(ImageFilter.GaussianBlur(8))
    return Image.alpha_composite(sh, lay)


def main():
    vo_path = OUTDIR / "video_only.mp4"
    au_path = OUTDIR / f"{PROJ['title']}.mp4"
    crf = str(SUB.get("video_crf", 14))
    ff = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-crf", crf, "-preset", "slow", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(vo_path),
    ], stdin=subprocess.PIPE)
    layers_dir = ensure_dir(OUTDIR / "qc")
    last_layer_saved = False
    f = 0
    proc_dir = resolve(CFG, "clips_proc")
    fade_a, fade_b = FADE["start_frame"], FADE["end_frame"]
    for i in range(N_SHOTS):
        cap = cv2.VideoCapture(str(proc_dir / f"s{i+1:02d}.mp4"))
        n = cuts[i + 1] - cuts[i]
        k = 0
        last = None
        while k < n:
            ok, fr = cap.read()
            if not ok:
                fr = last
            last = fr
            fr = fix_edges(f"s{i+1:02d}", fr)
            img = Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)).convert("RGBA")
            for L in (title_layer(f), card_layer(f, fr)):
                if L is not None:
                    img = Image.alpha_composite(img, L)
                    if f >= LAST["start_frame"] and not last_layer_saved:
                        np.save(str(layers_dir / "last_card_layer.npy"), np.array(L))
                        last_layer_saved = True
            if f >= fade_a:
                img = Image.blend(img, Image.new("RGBA", (W, H), (0, 0, 0, 255)), (f - (fade_a - 1)) / max(1, fade_b - fade_a))
            arr = np.array(img.convert("RGB"))
            ff.stdin.write(arr.tobytes())
            f += 1
            k += 1
        cap.release()
    ff.stdin.close()
    ff.wait()

    mix = resolve(CFG, "mix_dir") / (CFG["bgm"]["mix_name"] + ".wav")
    audio = mix if mix.exists() else resolve(CFG, "audio")
    dur = SUB.get("mux_duration_s", shots_doc.get("duration_s", f / FPS))
    if audio.exists():
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(vo_path), "-i", str(audio),
            "-map", "0:v", "-map", "1:a", "-c:v", "copy",
            "-af", "apad", "-t", str(dur), "-c:a", "aac", "-b:a", SUB.get("audio_bitrate", "320k"),
            "-movflags", "+faststart", str(au_path),
        ], check=True)
        print("wrote", vo_path, au_path)
    else:
        print("wrote", vo_path, f"（未找到音轨 {audio}，只输出无声版）")

    metrics_out = {
        "cards": [{k: (round(v, 2) if isinstance(v, float) else v) for k, v in c.items()} for c in CARDS],
        "last": dict(
            en_font=round(s_en, 2), en_wh=[rw_en, rh_en], zh_font=round(s_zh, 2), zh_wh=[rw_zh, rh_zh],
            en_baseline=LAST["en_baseline"], zh_baseline=LAST["zh_baseline"],
        ),
        "baseline_first_three": BASELINE, "crest": CREST,
    }
    (layers_dir / "type_metrics.json").write_text(json.dumps(metrics_out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("frames", f)


if __name__ == "__main__":
    main()
