#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""底曲（config.paths.audio，请使用自己有授权的音乐）不动，在精选节点叠加真实录音采样：大鼓/唢呐/三味线(三弦近亲)/锣/马蹄。
输出 mix_orig_plus_v1.wav 与 mix_orig_plus_drumonly.wav，并写出节点表。"""
import os, re, json, subprocess, tempfile, sys, numpy as np, soundfile as sf
from scipy import signal
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from project import load_config, load_shots, resolve, ensure_dir
_CFG = load_config()
H = str(resolve(_CFG, "mix_dir")); os.makedirs(H, exist_ok=True)
SR = _CFG.get("bgm", {}).get("sr", 44100)
REF = str(resolve(_CFG, "audio")); SMP = str(resolve(_CFG, "samples_dir"))
_shots = load_shots(_CFG)["shots"]
S = {s["no"]: s["start"] for s in _shots}
E = {s["no"]: s["end"] for s in _shots}
ref, sr = sf.read(REF); assert sr == SR and ref.shape[1] == 2; N = len(ref)
def smp(n): y, s = sf.read(f'{SMP}/{n}.wav'); assert s == SR; return y.T
def db(x): return 10 ** (x / 20)
def lufs(y):
    t = tempfile.mktemp(suffix='.wav'); sf.write(t, y, SR, subtype='FLOAT')
    o = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', t, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
    os.remove(t); return float(re.findall(r'I:\s+(-?[\d.]+) LUFS', o)[-1]), float(re.findall(r'Peak:\s+(-?[\d.]+) dBFS', o)[-1])
def sos(kind, f): return signal.butter(2, f, kind, fs=SR, output='sos')

# ---------------- 节点表 ----------------
# (时间, 乐器, 素材, 峰值增益dB, 声像, 对齐类型 cut=落在画面切点, off=半拍/装饰, 说明)
nodes = []
CUT_LIST = [S[i] for i in range(2, 37)]
def N_(t, inst, sample, g, pan=0.0, kind='cut', note=''): nodes.append(dict(t=round(t, 3), inst=inst, sample=sample, g=g, pan=pan, kind=kind, note=note))
# 大鼓：补底曲在“无低频重拍”的切点上的低端，并在高光处加重
for i in (7, 9, 11, 13, 15): N_(S[i], '大鼓', 'dagu_center_soft', -11, 0, 'cut', '底曲该拍无低频重拍，补一记轻鼓(咚)')
N_(S[16], '大鼓', 'dagu_center_loud', -8, 0, 'cut', '“There’s”起点重击(与唢呐花舌同点)')
for k, t in enumerate([12.02, 12.14, 12.24, 12.32, 12.38, 12.42]): N_(t, '大鼓', 'dagu_center_soft', -17 + k * 1.2, 0, 'off', '擂鼓加速滚奏，在12.625切点前0.2秒收住，不糊重拍')
N_(S[17], '大鼓', 'dagu_center_loud', -6, 0, 'cut', '擂鼓后重击')
N_(S[18], '大鼓', 'dagu_center_soft', -9, 0, 'cut', '')
N_(S[20], '大鼓', 'dagu_center_loud', -5, 0, 'cut', '“more to” 起点，与唢呐下滑同点')
N_(S[21], '大鼓', 'dagu_center_soft', -10, 0, 'cut', ''); N_(S[22], '大鼓', 'dagu_center_soft', -10, 0, 'cut', '')
N_(S[23], '大鼓', 'dagu_center_loud', -4, 0, 'cut', '底曲此处几乎无低频(0.9倍)，补重击；与唢呐长音同点')
N_(S[24], '大鼓', 'dagu_center_soft', -10, 0, 'cut', ''); N_(S[25], '大鼓', 'dagu_center_soft', -10, 0, 'cut', '')
N_(S[26], '大鼓', 'dagu_center_soft', -8, 0, 'cut', ''); N_(S[27], '大鼓', 'dagu_center_loud', -5, 0, 'cut', '进入0.2秒一镜的密集段前的重击')
for i in (29, 31, 33): N_(S[i], '大鼓', 'dagu_center_soft', -11, 0, 'cut', '密集段每隔一镜补一记，保持军鼓清晰')
N_(S[35], '大鼓', 'dagu_center_loud', -5, 0, 'cut', '空间站+地球')
N_(S[36], '大鼓', 'dagu_center_loud', -2, 0, 'cut', '最后一击')
te = S[36] + 4 * (E[36] - S[36]) / 8
N_(te, '大鼓', 'dagu_center_loud', -8, 0, 'cut', '4拍后收束于主音')
# 唢呐（啸呗）
N_(S[16], '唢呐', 'suona_flutter_E6', -17, 0.1, 'cut', '“There’s”：花舌短句 E6')
N_(S[20], '唢呐', 'suona_slide_E6', -17, 0.1, 'cut', '“more to”：长音尾+滑音下行')
N_(S[23], '唢呐', 'suona_hold_D6', -17, 0.1, 'cut', '“discover”：D6 长音短句')
t_sw = S[36] - 1.207 / (2 ** (-0.26 / 12))  # 长音起点(原采样1.207s，经-0.26半音变速)对准最后一击
N_(t_sw, '唢呐', 'suona_full_E6', -15, 0.0, 'build', '花舌铺垫自18.7s起，长音落在最后一击19.875s，约4拍后下滑收束')
# 三味线（三弦近亲）
for k, i in enumerate(range(6, 16)): N_((S[i] + E[i]) / 2, '三味线(三弦近亲)', f'sanxian_pluck{k % 6 + 1}_pc2', -18, -0.4 if k % 2 else -0.25, 'off', '后半拍拨弦切分')
# 锣
N_(S[36], '锣', 'gong_hit', -12, 0.2, 'cut', '最后一击叠加'); N_(te, '锣', 'gong_hit', -19, 0.2, 'cut', '收束')
# 马蹄（对应“马拉爬犁”镜头 9.0–9.54）
for k, tt_ in enumerate([9.0 + 0.24, 9.0 + 0.40]): N_(tt_, '马蹄', f'hoof{k + 1}', -17, 0.3, 'off', '马拉爬犁镜头内的小动作')
# ---- 对底曲真实击点吸附：叠加乐器的起音吸附到底曲该击的起音（限制在切点附近），避免与军鼓错开成“拖拍/糊”
def ref_transients():
    m = ref.mean(1); y = signal.sosfilt(signal.butter(4, [60, 6000], 'bandpass', fs=SR, output='sos'), m); e = np.abs(signal.hilbert(y))
    k = int(.002 * SR); e = np.convolve(e, np.ones(k) / k, 'same'); d = np.maximum(0, np.diff(e, prepend=0)); k = int(.003 * SR); d = np.convolve(d, np.ones(k) / k, 'same'); return d
_d = ref_transients()
def delta_for_cut(c):
    a, b = int((c - .05) * SR), int((c + .05) * SR); i = a + np.argmax(_d[a:b]); st = _d[i] / (np.median(_d[int((c - .3) * SR):int((c + .3) * SR)]) + 1e-9)
    return (float(np.clip(i / SR - c, -0.022, 0.022)) if st >= 4 else 0.012), (i / SR - c), st
for n in nodes:
    n['cut'] = n['t']
    if n['kind'] == 'cut' and any(abs(n['t'] - c) < 0.002 for c in CUT_LIST):
        dl, raw, st = delta_for_cut(n['t']); n['t'] = round(n['t'] + dl, 4); n['snap_ms'] = round(dl * 1000, 1); n['ref_transient_ms'] = round(raw * 1000, 1); n['ref_strength'] = round(st, 1)
nodes.sort(key=lambda n: n['t'])

# ---------------- 渲染 ----------------
def synth_ir(rt=1.4, seed=5):
    r = np.random.default_rng(seed); n = int(rt * SR); t = np.arange(n) / SR
    out = []
    for _ in range(2):
        x = r.standard_normal(n) * np.exp(-6.9 * t / rt); x = signal.sosfilt(sos('lowpass', 5000), x); out.append(x / np.sqrt(np.sum(x ** 2)))
    return out
IR = synth_ir()
TRIM = {'大鼓': -3.5, '唢呐': -2.0, '三味线(三弦近亲)': -1.0, '锣': -2.0, '马蹄': 0.0}
_lat = {}
def lat_of(name):
    # 样本内“起音”时延：幅度首次达到自身前0.3s峰值10%的位置(秒)；放置时扣除，使起音(而非样本首帧)落在节点时刻
    if name not in _lat:
        y = np.abs(smp(name)).max(0)[:int(.3 * SR)]; _lat[name] = float(np.argmax(y > 0.10 * y.max()) / SR)
    return _lat[name]
def render_node(n):
    y = smp(n['sample']).copy() * db(n['g'] + TRIM[n['inst']])
    if n['inst'] == '大鼓': y = signal.sosfilt(sos('lowpass', 3500), signal.sosfilt(sos('highpass', 30), y, axis=1), axis=1)
    if n['inst'] in ('唢呐', '三味线(三弦近亲)'): y = signal.sosfilt(sos('highpass', 250), y, axis=1)
    if abs(n['pan']) > 1e-6:
        a = (n['pan'] + 1) * np.pi / 4; y = np.stack([y[0] * np.cos(a) * 1.414, y[1] * np.sin(a) * 1.414])
    i = int(round((n['t'] - (0.0 if n['kind'] == 'build' else lat_of(n['sample']))) * SR)); o = np.zeros((2, N)); i0 = max(i, 0)
    if i < 0: y = y[:, -i:]
    L = min(y.shape[1], N - i0); o[:, i0:i0 + L] = y[:, :L]; return o
def render(sel):
    stems = {}
    for n in nodes:
        if n['inst'] in sel: stems[n['inst']] = stems.get(n['inst'], 0) + render_node(n)
    return stems
def spatial(stems):
    out = np.zeros((2, N))
    for k, st in stems.items():
        out += st
        if k in ('唢呐', '三味线(三弦近亲)', '锣'):   # 轻混响，融入底曲空间
            wl = signal.fftconvolve(st[0], IR[0])[:N] * 0.35; wr = signal.fftconvolve(st[1], IR[1])[:N] * 0.35; out += np.stack([wl, wr])
    return out

if __name__ == '__main__':
    ref_l, ref_p = lufs(ref)
    res = {}
    for name, sel in [('mix_orig_plus_v1', ('大鼓', '唢呐', '三味线(三弦近亲)', '锣', '马蹄')), ('mix_orig_plus_drumonly', ('大鼓',))]:
        stems = render(sel); ov = spatial(stems); mix = ref + ov.T
        # 响度不超过底曲：线性衰减到 ref 的 LUFS；真峰值不高于底曲真峰值
        # 先线性增益到不高于底曲响度，再用软限幅(过采样真峰值反馈)把真峰值压到 <= 底曲真峰值，响度回读校正
        tp_max = min(ref_p, -1.4); ceil = 0.88; base = mix.copy(); g = 1.0
        for _ in range(10):
            l0, _p = lufs(base * g); g *= db(ref_l - 0.1 - l0)
            y_ = base * g; th = ceil * 0.7; a_ = np.abs(y_)
            y_ = np.where(a_ > th, np.sign(y_) * (th + (ceil - th) * np.tanh((a_ - th) / (ceil - th))), y_)
            tp = 20 * np.log10(np.abs(signal.resample_poly(y_, 4, 1, axis=0)).max())
            if tp > tp_max + 0.05: ceil *= 10 ** ((tp_max - tp) / 20) * 0.995; continue
            l1_, _ = lufs(y_)
            if abs(l1_ - (ref_l - 0.1)) < 0.06: break
        mix = y_; l1, p1 = lufs(mix)
        sf.write(f'{H}/{name}.wav', mix, SR, subtype='PCM_16'); 
        res[name] = dict(lufs=l1, truepeak=p1, ref_attenuation_dB=round(20 * np.log10(g), 2), ref_lufs=ref_l, ref_truepeak=ref_p)
        # 叠加干声单独存，便于验证
        np.save(str(Path(H)/f'{name}_overlay.npy'), (ov * g).T.astype(np.float32))
        print(name, res[name])
    json.dump(dict(nodes=nodes, result=res), open(f'{H}/mix_nodes.json', 'w'), ensure_ascii=False, indent=1)
