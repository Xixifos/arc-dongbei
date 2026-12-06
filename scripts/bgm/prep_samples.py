#!/usr/bin/env python3
"""把下载的原始真实录音切成可用素材 -> samples/*.wav（44.1k 立体声 float->PCM16）。
变调一律用“变速法 (varispeed)”，幅度均 ≤ 3 半音，避免相位声码器的失真。"""
import os, sys, numpy as np, librosa, soundfile as sf
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from project import load_config, resolve, ensure_dir
_CFG = load_config()
RAW = str(resolve(_CFG, "samples_raw") / "wav")
OUT = str(ensure_dir(resolve(_CFG, "samples_dir")))
SR = _CFG.get("bgm", {}).get("sr", 44100)
H = OUT
def load(p):
    y, sr = librosa.load(p, sr=SR, mono=False); return y if y.ndim == 2 else np.stack([y, y])
def vari(y, semis):          # 变速变调
    if abs(semis) < 1e-6: return y
    r = 2 ** (semis / 12.0)
    return np.stack([librosa.resample(c, orig_sr=SR * r, target_sr=SR, res_type='soxr_hq') for c in y])
def fade(y, a=0.002, b=0.05):
    y = y.copy(); n = y.shape[1]; na, nb = int(a * SR), int(b * SR)
    if na: y[:, :na] *= np.linspace(0, 1, na)
    if nb: y[:, n - nb:] *= np.linspace(1, 0, nb) ** 2
    return y
def onset_idx(y, thr=0.04):
    m = np.abs(y).max(0); k = np.argmax(m > thr * m.max()); return max(0, k - int(0.003 * SR))
def save(name, y, peak=0.9):
    y = y / (np.abs(y).max() + 1e-9) * peak; sf.write(f'{OUT}/{name}.wav', y.T, SR, subtype='PCM_16'); print(name, round(y.shape[1] / SR, 2), 's')
def f_peak(y, lo=40, hi=300, dur=0.4):
    m = y.mean(0); seg = m[:int(dur * SR)]; F = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))); f = np.fft.rfftfreq(len(seg), 1 / SR); k = (f > lo) & (f < hi); return f[k][np.argmax(F[k])]

# ---- 大鼓 dagu (Freesound sazanami12, CC0) : 基音约 85Hz -> 调到 E2 (82.4Hz)
for sid, name, dur in [(856549, 'dagu_center_loud', 2.2), (856550, 'dagu_center_soft', 1.8), (856551, 'dagu_edge_loud', 2.2), (856559, 'dagu_rim_loud', 1.2)]:
    y = load(f'{RAW}/{sid}_sazanami12.wav'); y = y[:, onset_idx(y):]
    fp = f_peak(y[:, :int(.5 * SR)]); semi = -0.5 if name.startswith('dagu_center') else 0
    semi = float(np.clip(semi, -3, 3)); y = vari(y, semi)[:, :int(dur * SR)]; print(name, 'f_peak', round(fp, 1), 'shift', round(semi, 2))
    save(name, fade(y, 0.0005, 0.25))

# ---- 唢呐 suona (Freesound jiemojiemo, CC0): 基频约1337Hz≈E6(+26音分) -> 校到 E6
y = load(f'{RAW}/514114_jiemojiemo.wav'); y = vari(y, -0.26)
print('suona len', y.shape[1] / SR)
save('suona_full_E6', fade(y, 0.003, 0.14))                       # 花舌→长音→下滑，整段 (校准后约 3.74s)
save('suona_flutter_E6', fade(y[:, int(0.30 * SR):int(0.95 * SR)], 0.004, 0.05))   # 花舌短句(约0.65s)
save('suona_slide_E6', fade(y[:, int(3.05 * SR):], 0.01, 0.14))   # 长音尾 + 下滑
y2 = vari(y, -2.0)                                                # D6 版
save('suona_flutter_D6', fade(y2[:, int(0.30 * SR):int(0.95 * SR)], 0.004, 0.05))
save('suona_hold_D6', fade(y2[:, int(1.55 * SR):int(2.30 * SR)], 0.03, 0.12))      # 长音中段(约0.75s)

# ---- 三弦（找不到三弦：用日本三味线 shamisen —— 三弦的近亲，同为蛇皮三弦拨奏）(Freesound claywh, CC0)
y = load(f'{RAW}/721267_claywh.wav')[:, :int(23 * SR)]
m = y.mean(0); on = librosa.onset.onset_detect(y=m, sr=SR, units='samples', backtrack=True, pre_max=3, post_max=3, delta=0.08, wait=4)
env = librosa.feature.rms(y=m, frame_length=1024, hop_length=256)[0]
cands = []
for o in on:
    seg = m[o:o + int(0.30 * SR)]
    if len(seg) < int(0.3 * SR): continue
    pre = np.abs(m[max(0, o - int(0.05 * SR)):o]).mean() + 1e-6; pk = np.abs(seg[:int(.02 * SR)]).max()
    ch = librosa.feature.chroma_cqt(y=seg, sr=SR).mean(1); pc = int(np.argmax(ch))
    cands.append((o, pk / pre, pc, float(ch.max() / ch.sum())))
cands.sort(key=lambda c: -c[1])
# 以 +2 半音(D->E, A->B, E->F#)变调后与底曲 E/B/F# 吻合：只保留音名 D(2) A(9) E(4)
keep = [c for c in cands if c[2] in (2, 9, 4) and c[3] > 0.22][:8]
print('shamisen picks (sample idx, sharpness, pc, purity):', [(round(c[0] / SR, 2), round(c[1], 1), c[2], round(c[3], 2)) for c in keep])
for i, (o, *_r) in enumerate(keep):
    s = y[:, max(0, o - int(0.002 * SR)):o + int(0.42 * SR)]; s = vari(s, +2.0)
    save(f'sanxian_pluck{i + 1}_pc{keep[i][2]}', fade(s, 0.001, 0.12))

# ---- 锣 gong (Wikimedia Commons, the_very_Real_Horst, CC0)
y = load(f'{RAW}/gong.wav'); mm = np.abs(y).max(0); g0 = np.argmax(mm > 0.1 * mm.max())
print('gong first strong at', g0 / SR); save('gong_hit', fade(y[:, max(0, g0 - int(.003 * SR)):max(0, g0 - int(.003 * SR)) + int(7.0 * SR)], 0.0005, 1.5))

# ---- 马蹄 (Freesound swiftoid, CC0)：切 3 个干净的蹄声
y = load(f'{RAW}/182504_swiftoid.wav'); m = y.mean(0)
on = librosa.onset.onset_detect(y=m, sr=SR, units='samples', backtrack=True, delta=0.1, wait=8)
sc = []
for o in on:
    if o < int(1 * SR) or o > int(20 * SR): continue
    pk = np.abs(m[o:o + int(.03 * SR)]).max(); nxt = np.abs(m[o + int(.2 * SR):o + int(.3 * SR)]).max()
    sc.append((pk / (nxt + 1e-6), o, pk))
sc.sort(reverse=True)
for i, (r, o, pk) in enumerate(sc[:3]):
    save(f'hoof{i + 1}', fade(y[:, o - int(.002 * SR):o + int(.16 * SR)], 0.0005, 0.06)); print('  hoof', i + 1, round(o / SR, 2), 'isolation', round(r, 1))
