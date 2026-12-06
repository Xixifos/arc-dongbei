#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从你自己的音乐里检测 BPM、拍点和打击起音。

可选：再传入一条已经剪好的视频，用画面差分标出硬切，便于和鼓点对照。
切点不要直接采用自动结果，请人工核对后写入 config/shots.json。

用法：
  python scripts/detect_cuts.py audio/base.wav
  python scripts/detect_cuts.py audio/base.wav --video path/to/edit.mp4
  python scripts/detect_cuts.py audio/base.wav -o work/cuts_raw.json
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import load_config, resolve, ensure_dir


def _as_float_list(a):
    a = np.asarray(a).reshape(-1)
    return [float(x) for x in a]


def analyze_audio(path, sr=22050):
    import librosa
    from scipy.signal import find_peaks

    y, sr = librosa.load(path, sr=sr)
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr, units="time")
    yp = librosa.effects.percussive(y)
    oenv = librosa.onset.onset_strength(y=yp, sr=sr)
    on = librosa.onset.onset_detect(onset_envelope=oenv, sr=sr, units="time", backtrack=False)
    S = np.abs(librosa.stft(yp))
    f = librosa.fft_frequencies(sr=sr)
    sn = S[(f > 1500) & (f < 6000)].sum(0)
    sn = np.maximum(0, np.diff(sn, prepend=0))
    t = librosa.frames_to_time(np.arange(len(sn)), sr=sr)
    pk, _ = find_peaks(sn, height=sn.max() * 0.25, distance=4)
    snare = t[pk]
    tempo = float(np.atleast_1d(tempo)[0])
    return dict(
        audio=str(path),
        sr=sr,
        duration_s=float(len(y) / sr),
        tempo=tempo,
        beats=_as_float_list(beats),
        onsets=_as_float_list(on),
        snare=_as_float_list(snare),
    )


def analyze_video(path):
    import cv2

    cap = cv2.VideoCapture(str(path))
    fps = cap.get(5) or 24.0
    prev = None
    diffs = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        g = cv2.cvtColor(cv2.resize(fr, (160, 90)), cv2.COLOR_BGR2GRAY).astype(float)
        diffs.append(0 if prev is None else np.abs(g - prev).mean())
        prev = g
    cap.release()
    d = np.array(diffs)
    med = np.median(d)
    cuts = [
        i
        for i in range(1, len(d))
        if d[i] > max(12, med * 6) and d[i] >= d[i - 1] and (i + 1 >= len(d) or d[i] >= d[i + 1])
    ]
    return dict(
        video=str(path),
        fps=float(fps),
        n_frames=int(len(d)),
        cuts_s=[round(c / fps, 3) for c in cuts],
        cut_frames=cuts,
    )


def main():
    cfg = load_config()
    default_audio = resolve(cfg, "audio")
    default_out = resolve(cfg, "cuts_raw")
    ap = argparse.ArgumentParser(description="从音乐检测 BPM / 拍点 / 起音，可选检测视频硬切")
    ap.add_argument("audio", nargs="?", default=str(default_audio), help="你的音乐文件（wav/mp3 等）")
    ap.add_argument("--video", default=None, help="可选：已有成片或粗剪，用于画面差分切点")
    ap.add_argument("-o", "--out", default=str(default_out), help="输出 JSON")
    args = ap.parse_args()
    audio = Path(args.audio)
    if not audio.exists():
        sys.exit(f"找不到音频：{audio}\n请把有授权的音乐放到该路径，或在命令行传入路径。")
    out = analyze_audio(audio)
    print("tempo", out["tempo"], "beats", len(out["beats"]), "onsets", len(out["onsets"]), "snare", len(out["snare"]))
    if args.video:
        v = analyze_video(args.video)
        out.update(v)
        print("fps", v["fps"], "cuts", v["cuts_s"])
    dest = Path(args.out)
    ensure_dir(dest.parent)
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", dest)
    print("请人工核对切点后，把镜头起止写入 config/shots.json。")


if __name__ == "__main__":
    main()
