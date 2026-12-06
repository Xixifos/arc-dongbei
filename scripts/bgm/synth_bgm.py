#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《弧线东北》BGM 程序合成（纯 numpy/scipy，无采样、无外部音色库）
用法: python scripts/bgm/synth_bgm.py   -> 输出 bgm_dongbei_v1A.wav / bgm_dongbei_v1B.wav
A: 唢呐(啸呗) + 东北大鼓 + 锣镲，D宫调式，热闹喜庆
B: 板胡 + 三弦 + 冰雪风声 + 低沉大鼓，E羽调式，苍凉
"""
import re, sys, os, numpy as np
from scipy import signal
import soundfile as sf

SR = 44100
DUR = 24.04
N = int(SR * DUR)
from pathlib import Path as _Path
import sys as _sys
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from project import load_config as _load_config, resolve as _resolve, ensure_dir as _ensure_dir
_CFG = _load_config()
HERE = str(_ensure_dir(_resolve(_CFG, "mix_dir")))
rng = np.random.default_rng(20261203)

# ---------------- 切点 ----------------
def load_cuts():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from project import load_shots
    S, E = {}, {}
    for s in load_shots()["shots"]:
        S[s["no"]] = float(s["start"]); E[s["no"]] = float(s["end"])
    return S, E
S, E = load_cuts()
CUTS = [S[i] for i in range(2, 37)]           # 35 个切点

# ---------------- 基础工具 ----------------
def hz(m): return 440.0 * 2 ** ((m - 69) / 12.0)
def tt(d): return np.arange(int(d * SR)) / SR
def noise(d): return rng.standard_normal(int(d * SR))
def bp(x, lo, hi, order=2):
    return signal.sosfilt(signal.butter(order, [lo, hi], 'bandpass', fs=SR, output='sos'), x)
def hp(x, f, order=2): return signal.sosfilt(signal.butter(order, f, 'highpass', fs=SR, output='sos'), x)
def lp(x, f, order=2): return signal.sosfilt(signal.butter(order, f, 'lowpass', fs=SR, output='sos'), x)
def smooth_noise(d, fc):
    n = int(round(d * SR)); x = lp(noise(d + 1.0), fc, 2)[int(0.5 * SR):int(0.5 * SR) + n]
    return x / (np.std(x) + 1e-9)
def sn(n, fc):
    x = lp(rng.standard_normal(n + SR), fc, 2)[SR // 2:SR // 2 + n]
    return x / (np.std(x) + 1e-9)
def bn(n, lo, hi): return bp(rng.standard_normal(n), lo, hi)

class Bus:
    def __init__(self): self.L = np.zeros(N + SR * 4); self.R = np.zeros(N + SR * 4)
    def add(self, x, t0, gain=1.0, pan=0.0):
        i = int(round(t0 * SR));
        if i < 0: x = x[-i:]; i = 0
        n = min(len(x), len(self.L) - i)
        if n <= 0: return
        a = (pan + 1) * np.pi / 4
        self.L[i:i + n] += x[:n] * gain * np.cos(a); self.R[i:i + n] += x[:n] * gain * np.sin(a)
    def add_st(self, l, r, t0, gain=1.0):
        i = int(round(t0 * SR)); n = min(len(l), len(self.L) - i)
        self.L[i:i + n] += l[:n] * gain; self.R[i:i + n] += r[:n] * gain

def make_ir(rt=1.8, dark=5500, seed=1):
    r = np.random.default_rng(seed); n = int(rt * SR); t = np.arange(n) / SR
    out = []
    for _ in range(2):
        x = r.standard_normal(n) * np.exp(-6.9 * t / rt)
        x = lp(x, dark, 1); x[:int(0.012 * SR)] *= np.linspace(0, 1, int(0.012 * SR))
        out.append(x)
    return out

def reverb(bus, rt, dark, seed=1):
    irL, irR = make_ir(rt, dark, seed)
    L = signal.fftconvolve(bus.L, irL)[:len(bus.L)] * 0.05
    R = signal.fftconvolve(bus.R, irR)[:len(bus.R)] * 0.05
    return L, R

# ---------------- 打击乐 ----------------
def dagu(size=1.0, pitch=1.0):
    """东北大鼓：音高下滑的皮面基音 + 低通噪声闷响 + 鼓槌击点"""
    d = 0.35 + 0.5 * size; t = tt(d)
    f = (70 + 95 * np.exp(-t / 0.04)) * pitch
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t / (0.10 + 0.12 * size)) + 0.35 * np.sin(1.58 * ph) * np.exp(-t / 0.06)
    thump = lp(noise(d), 450) * np.exp(-t / 0.035) * 1.6
    click = hp(noise(d), 1800) * np.exp(-t / 0.004) * 0.5
    x = body + thump + click
    return x / np.max(np.abs(x))

def luo(f0=540, decay=1.0, big=False):
    """锣：模态合成，初始略降调（中国锣特有的“咣”），带敲击噪声"""
    d = 0.6 + 2.2 * decay; t = tt(d)
    ratios = [1, 1.51, 2.03, 2.53, 3.10, 4.17, 5.40, 6.9]
    amps = [1, .75, .65, .45, .4, .28, .18, .12]
    x = np.zeros_like(t)
    for r, a in zip(ratios, amps):
        f = f0 * r * (1 + 0.04 * np.exp(-t / 0.12))
        ph = 2 * np.pi * np.cumsum(f) / SR
        x += a * np.sin(ph + r) * np.exp(-t / (decay * 0.9 / (r ** 0.6)))
        # 拍音(轻微失谐)产生锣的“颤”
        x += 0.5 * a * np.sin(2 * np.pi * np.cumsum(f * 1.006) / SR) * np.exp(-t / (decay * 0.8 / (r ** 0.6)))
    x += hp(noise(d), 2500) * np.exp(-t / 0.03) * 0.7
    return x / np.max(np.abs(x))

_cym_f = np.random.default_rng(7).uniform(3200, 11000, 18)
def cha(open_=False):
    """镲/铙钹：高频噪声 + 非谐波模态"""
    dec = 1.3 if open_ else 0.11; d = dec * 4 + 0.05; t = tt(d)
    x = hp(noise(d), 4500) * np.exp(-t / (dec * 0.8))
    for f in _cym_f: x += 0.25 * np.sin(2 * np.pi * f * t + f) * np.exp(-t / (dec * rng.uniform(.5, 1)))
    x += hp(noise(d), 7000) * np.exp(-t / 0.006) * 0.8
    return x / np.max(np.abs(x))

def bang(f=1900):
    """梆子（二人转手板/梆子的清脆木声）"""
    d = 0.12; t = tt(d)
    x = np.sin(2 * np.pi * f * t) * np.exp(-t / 0.018) + 0.6 * np.sin(2 * np.pi * f * 1.6 * t) * np.exp(-t / 0.012)
    x += 0.5 * bp(noise(d), 800, 5000) * np.exp(-t / 0.004)
    return x / np.max(np.abs(x))

def hoof(f=430):
    """马蹄：空腔木壳声"""
    d = 0.12; t = tt(d)
    x = np.sin(2 * np.pi * f * t * (1 + .3 * np.exp(-t / .01))) * np.exp(-t / 0.022) + 0.5 * np.sin(2 * np.pi * f * 1.9 * t) * np.exp(-t / 0.012)
    x += 0.5 * lp(noise(d), 3200) * np.exp(-t / 0.004)
    return x / np.max(np.abs(x))

def swish(d=0.16):
    """手绢甩动：带通噪声包络，左右扫声"""
    t = tt(d); env = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 2
    l = bp(noise(d), 2200, 6500) * env; r = bp(noise(d), 2200, 6500) * env
    sweep = np.linspace(0, 1, len(t)); return l * (1 - sweep) * 1.5, r * sweep * 1.5

def ice(f=4200):
    """窗冰/冰凌清脆声：非谐波玻璃模态，快衰"""
    d = 1.2; t = tt(d); x = np.zeros_like(t)
    for r, a, dc in [(1, 1, .35), (2.76, .7, .22), (5.4, .45, .12), (8.93, .25, .07)]:
        x += a * np.sin(2 * np.pi * f * r * t) * np.exp(-t / dc)
    x += hp(noise(d), 6000) * np.exp(-t / 0.004) * 0.6
    return x / np.max(np.abs(x))

def rev_cym(d=0.9):
    t = tt(d); x = hp(noise(d), 3500) * (t / d) ** 3
    return x / np.max(np.abs(x))

def wind(d, amp_curve=None):
    """冰雪风声：多频带噪声 + 阵风包络 + 窄带啸叫"""
    t = tt(d); x = np.zeros_like(t)
    for fc, q, g in [(220, 1.5, 1.0), (520, 2, .9), (1100, 2.5, .6), (2300, 3, .35)]:
        gust = np.clip(0.55 + 0.45 * smooth_noise(d, 0.5 + fc / 2500), 0, None) ** 2
        x += g * bp(noise(d), fc / 1.4, fc * 1.4, 2) * gust
    gust = np.clip(0.5 + 0.5 * smooth_noise(d, 0.7), 0, None)
    for f in (1850, 2430):
        x += 0.04 * np.sin(2 * np.pi * (f + 40 * smooth_noise(d, 1.0)).cumsum() / SR) * gust
    x /= np.std(x) * 4
    if amp_curve is not None: x *= amp_curve(t)
    return x

# ---------------- 旋律乐器 ----------------
def pitch_contour(n, midi, orn):
    t = np.arange(n) / SR
    off = np.zeros(n)
    if 'from' in orn: off += orn['from'] * np.exp(-t / orn.get('tau', 0.07))            # 滑音：从邻音滑入
    if 'to' in orn:                                                                      # 尾部滑向
        k = orn.get('to_t', 0.2); tail = np.clip((t - (n / SR - k)) / k, 0, 1); off += orn['to'] * tail ** 2
    if orn.get('mordent'):                                                               # 波音：主音-上邻音-主音
        a = np.zeros(n); u = int(0.04 * SR)
        a[u:2 * u] = orn['mordent']; off += signal.fftconvolve(a, np.hanning(u // 2 * 2 + 1) / np.hanning(u // 2 * 2 + 1).sum())[:n]
    vd = orn.get('vib', 0.0)
    if vd: off += vd * np.sin(2 * np.pi * orn.get('vr', 5.5) * t) * np.clip((t - 0.15) / 0.3, 0, 1)
    off += 0.06 * sn(n, 4)   # 微小气息抖动
    return midi + off

def additive(f, formants, p, fmax=9000, K=48):
    ph = 2 * np.pi * np.cumsum(f) / SR; x = np.zeros(len(f))
    for k in range(1, K + 1):
        fk = k * f
        if np.min(fk) > fmax: break
        w = k ** (-p)
        form = 1.0
        for fc, bw, g in formants: form = form + g * np.exp(-((fk - fc) / bw) ** 2)
        w = w * form * np.clip((fmax - fk) / 2500, 0, 1)
        x += w * np.sin(k * ph + 0.7 * k)
    return x

def suona(midi, d, orn=None, vel=1.0):
    """唢呐（啸呗）：双簧锥管，全谐波+鼻音共振峰+喇叭口高频；花舌=25-30Hz 幅度颤动；滑音/波音"""
    orn = orn or {}; n = int((d + 0.12) * SR); t = np.arange(n) / SR
    m = pitch_contour(n, midi, dict(orn, vib=orn.get('vib', 0.18), vr=orn.get('vr', 5.8)))
    f = hz(m) * (1 + 0.0015 * sn(n, 8))
    x = additive(f, [(1250, 450, 2.5), (2700, 700, 1.2), (4200, 900, 0.3)], 0.85, fmax=7000)
    x += 0.6 * additive(hz(m + 0.06), [(1250, 450, 2.5), (2700, 700, 1.2)], 0.95, fmax=7000)   # 轻微失谐的第二簧
    x += 0.15 * bn(n, 1500, 5000)                                # 簧片气息
    env = np.clip(t / 0.03, 0, 1) * (1 + 0.35 * np.exp(-t / 0.05))                   # 起音略冲
    env *= (0.8 + 0.2 * np.clip(t / 0.4, 0, 1))
    rel = int(0.09 * SR); env[len(t) - rel:] *= np.linspace(1, 0, rel)
    if orn.get('flutter'):
        fl = 0.55 + 0.45 * np.sign(np.sin(2 * np.pi * orn.get('fr', 26) * t))
        fl = lp(fl, 120, 2); env *= np.where(t > orn.get('fl_from', 0.15), fl, 1)
    return x * env * vel / (np.std(x) * 4)

def banhu(midi, d, orn=None, vel=1.0):
    """板胡：椰壳蒙桐木面板的明亮鼻音，弓擦噪声，滑指/揉弦"""
    orn = orn or {}; n = int((d + 0.15) * SR); t = np.arange(n) / SR
    m = pitch_contour(n, midi, dict(orn, vib=orn.get('vib', 0.28), vr=orn.get('vr', 5.2)))
    f = hz(m)
    x = additive(f, [(1500, 500, 3.0), (3100, 700, 1.4), (700, 250, 1.0)], 1.05, fmax=7500)
    bow = bn(n, 1200, 4500) * (0.10 + 0.05 * sn(n, 12))
    x = x / (np.std(x) * 4) + bow * 0.5
    env = np.clip(t / 0.06, 0, 1) ** 1.3 * (0.75 + 0.25 * np.clip(t / 0.5, 0, 1))
    if orn.get('swell'): env *= (0.35 + 0.65 * np.clip(t / (d * 0.8), 0, 1))
    rel = int(0.12 * SR); env[len(t) - rel:] *= np.linspace(1, 0, rel)
    if orn.get('trem'): env *= (0.7 + 0.3 * np.sin(2 * np.pi * 14 * t))
    return x * env * vel

def sanxian(midi, d=1.0, vel=1.0):
    """三弦拨奏（B 版低音切分）：加性谐波、高次快衰"""
    t = tt(d); f0 = hz(midi); x = np.zeros_like(t)
    for k in range(1, 14):
        x += (1.0 / k) * np.sin(2 * np.pi * f0 * k * (1 + 0.0004 * k * k) * t + k) * np.exp(-t / (0.5 / (k ** 0.7)))
    x += 0.4 * hp(noise(d), 2500) * np.exp(-t / 0.006)
    return x / np.max(np.abs(x)) * vel

# ---------------- 五声音阶映射 ----------------
PCS_A = [2, 4, 6, 9, 11]      # D E F# A B  (D宫)
PCS_B = [2, 4, 7, 9, 11]      # D E G A B   (G宫，以 E 为主音 => E羽)
def pent_index(m):
    o, pc = divmod(int(round(m)), 12); return o * 5 + PCS_A.index(pc)
def to_B(m, shift=1, fold=93):
    p = pent_index(m) + shift; o, i = divmod(p, 5); r = 12 * o + PCS_B[i]
    while r > fold: r -= 12
    return r

# ---------------- 编曲（A 与 B 共用节拍骨架） ----------------
def shots():
    """每镜 (起, 止, 时长, 序号)"""
    return [(S[i], E[i], E[i] - S[i], i) for i in range(1, 37)]

def build_melody():
    """返回旋律音符 [(t, d, midi(D宫), orn, tag)]，tag='pk' 表示半拍（后半拍）音，B 版会略去"""
    M = []
    def add(t, d, m, tag='', **o): M.append((t, d, m, o, tag))
    # 起头：空旷长音（无律动）
    add(0.35, 1.0, 81, from_=-5, vib=0.25, swellflag=1)
    add(1.35, 1.35, 86, from_=-5, tau=0.12, vib=0.3, flutter=1, fl_from=0.6)
    # 2.29-6.46：每镜2拍，大开大合的第一句
    u = (S[3] - S[2]) / 2
    b = S[2]
    add(b, 1.55 * u, 81, from_=-4, tau=0.09, vib=0.2); add(b + 1.5 * u, 0.5 * u, 78, 'pk')
    b = S[3]
    add(b, 0.95 * u, 76, mordent=2); add(b + 1 * u, 0.5 * u, 78, 'pk'); add(b + 1.5 * u, 0.5 * u, 76, 'pk')
    b = S[4]
    add(b, 1.5 * u, 74, flutter=1, fl_from=0.3); add(b + 1.5 * u, 0.5 * u, 76, 'pk')
    b = S[5]
    add(b, 0.5 * u, 78, 'pk'); add(b + 0.5 * u, 0.5 * u, 81, 'pk'); add(b + 1.0 * u, 1.0 * u, 86, from_=-5, tau=0.08, flutter=1, fl_from=0.25)
    # 6.46-11.63：一镜一拍，后半拍切分的秧歌riff
    riff = [86, 81, 78, 81, 86, 88, 86, 81, 83, 81, 78, 76, 74, 76, 78, 81, 86, 90, 88, 86]
    for k in range(10):
        t0, t1 = S[6 + k], E[6 + k]; h = (t1 - t0) / 2
        add(t0, h * 0.9, riff[2 * k], mordent=2 if k % 4 == 2 else 0)
        add(t0 + h, h * 0.85, riff[2 * k + 1], 'pk')
    # 11.63-13.67 "There's"：逐镜爬升
    for i, m in [(16, 86), (17, 88), (18, 90), (19, 93)]:
        add(S[i], (E[i] - S[i]) * 0.95, m, flutter=1 if i == 16 else 0, fl_from=0.4)
    # 13.67-15.67 "more to"：下行回应
    add(S[20], (E[20] - S[20]) * 0.95, 93, vib=0.3, to=-5, to_t=0.3)
    add(S[21], (E[21] - S[21]) * 0.9, 90); add(S[22], (E[22] - S[22]) * 0.9, 88)
    # 15.67-17.92 "discover"：每切点一个重音+半拍装饰
    for i, m, g in [(23, 86, 81), (24, 90, 88), (25, 88, 86), (26, 93, 90)]:
        t0, d = S[i], E[i] - S[i]
        add(t0, d * 0.55, m); add(t0 + d * 0.5, d * 0.45, g, 'pk')
    # 17.92-19.88：每镜0.2秒，五声音阶快速上行（每个切点一个音）
    run = [81, 83, 86, 88, 90, 93, 95, 98]
    for k, i in enumerate(range(28, 36)):
        add(S[i] if i != 28 else S[27], (E[i] - S[i]) * 0.95, run[k])
    # 结尾：高音D6长音，花舌+滑音收到A5，4拍后落在主音D5收束
    t0 = S[36]; u = (E[36] - S[36]) / 8
    add(t0, 3.0 * u, 86, flutter=1, fl_from=0.4, vib=0.3)
    add(t0 + 3.0 * u, 1.0 * u, 81, from_=3, tau=0.08)
    add(t0 + 4.0 * u, 3.7 * u, 74, from_=7, tau=0.15, vib=0.2, to=0, flutter=0)
    return M

def render(style):
    A = (style == 'A')
    dry = Bus(); wet = Bus(); wnd = Bus(); drm = Bus()
    sh = shots()
    # ---- 风声（全程，A 轻 B 重）----
    fade_in = lambda t: np.clip(t / 0.8, 0, 1)
    wd = wind(DUR, lambda t: (0.9 if A else 1.3) * (0.35 + 0.65 * np.exp(-t / (1.8 if A else 3.0))) + (0.0 if A else 0.2))
    wl = wd; wr = np.roll(wd, 1500) * 0.9
    wnd.add_st(wl, wr, 0, 0.55 if A else 0.7)
    # ---- 旋律 ----
    M = build_melody()
    for (t, d, m, o, tag) in M:
        o = dict(o); 
        if 'from_' in o: o['from'] = o.pop('from_')
        o.pop('swellflag', None)
        if not o.get('mordent'): o.pop('mordent', None)
        if not o.get('flutter'): o.pop('flutter', None)
        if A:
            x = suona(m, d, o, 1.0); dry.add(x, t, 0.50 if m < 90 else 0.42, 0.05); wet.add(x, t, 0.5, 0.05)
            if t >= S[2] and t < S[6] or t >= S[36]:   # 板胡低八度衬托
                y = banhu(m - 12, d, {k: v for k, v in o.items() if k in ('from', 'tau', 'vib')}, 0.7); dry.add(y, t, 0.18, -0.35)
        else:
            if tag == 'pk' and S[6] <= t < S[16]: continue         # B 版：中段只保留落在切点上的长音，更苍凉
            mb = to_B(m); o2 = {k: v for k, v in o.items() if k not in ('flutter', 'fl_from')}
            o2['vib'] = 0.35; 
            if t < 1.0: o2['swell'] = 1
            if 'from' in o2: o2['from'] *= 1.0
            dd = d * (1.0 if t < S[6] or t >= S[36] else 1.25)
            x = banhu(mb, dd, o2, 1.0); dry.add(x, t, 0.55, 0.0); wet.add(x, t, 0.85, 0.0)
            if S[28] <= t < S[36]:   # 快切段：弓颤音增厚
                y = banhu(mb - 12, d, {'trem': 1}, 0.7); dry.add(y, t, 0.25, -0.3)
    # ---- 起头：无律动，仅风+长音+冰脆声+倒放镲（引入第一击）----
    for tm, f, g in ([(0.8, 4300, 0.10), (1.45, 5200, 0.08)] if A else [(0.9, 3900, 0.2), (1.55, 5100, 0.17)]):
        x = ice(f); dry.add(x, tm, g, 0.5); wet.add(x, tm, 0.6, 0.5)
    rc = lp(rev_cym(0.95), 8000, 1); dry.add(rc, S[2] - 0.96, 0.10 if A else 0.07, 0)
    # ---- 节奏骨架 ----
    def D(t, size=1.0, g=1.0, pan=-0.1, pitch=1.0): x = dagu(size, pitch); drm.add(x, t, g, pan); wet.add(x, t, 0.12 * g, pan)
    def L(t, f0=540, dec=1.0, g=1.0, pan=0.25): x = luo(f0, dec); drm.add(x, t, g, pan); wet.add(x, t, 0.35 * g, pan)
    def C(t, op=False, g=1.0, pan=0.35): x = lp(cha(op), 9000, 1); drm.add(x, t, g * (0.55 if A else 0.4), pan); wet.add(x, t, 0.08 * g, pan)
    def B(t, f=1900, g=1.0, pan=0.3): x = bang(f); drm.add(x, t, g, pan)
    def H(t, f=430, g=1.0, pan=-0.3): x = hoof(f); drm.add(x, t, g, pan)
    def W(t, g=1.0, d=0.16): l, r = swish(d); drm.add_st(l, r, t, g * 0.5)
    def I(t, f=4200, g=1.0): x = ice(f); drm.add(x, t, g * 0.1, rng.uniform(-.7, .7)); wet.add(x, t, g * 0.15, 0.3)
    def Sx(t, m, g=1.0, d=0.9): x = sanxian(m, d); drm.add(x, t, g, -0.25); wet.add(x, t, 0.4 * g, -0.25)

    q = 0   # 一拍镜头内的交替计数 => 咚咚呛
    for (a, b, d, i) in sh:
        if i == 1: continue
        # 切点重拍：每个切点必有清晰瞬态
        accent = i in (2, 6, 16, 20, 23, 27, 35, 36)
        if A:
            D(a, 1.0 + (0.8 if accent else 0), 1.15 if accent else 1.0, pitch=1.0 + 0.05 * (i % 3))
            if d >= 0.4 and i < 28: B(a, 2300, 0.45)   # 每个切点叠一个梆子脆击，确保画面重拍清晰
            if d > 0.2: pass
            if i >= 28 and i <= 34:
                (B if i % 2 == 0 else C)(a, *( (1900 + 120 * (i - 28),) if i % 2 == 0 else (False,) ), 0.9)   # 快切段：鼓+梆/镲交替
            elif d >= 0.4:
                if q % 2 == 1 or accent: C(a, i in (2, 16, 20, 23, 35), 0.9)
                if i in (8, 12, 18, 22, 26): L(a, 520 + 40 * (i % 3), 0.5, 0.7)
        else:
            if i >= 28 and i <= 34: B(a, 1500 + 150 * (i - 28), 1.0)
            else:
                B(a, 1500, 0.9) if d < 0.9 else None
            D(a, 1.2 if accent else 1.0, 1.1 if accent else 0.9, pan=0.0, pitch=0.8)
            if d >= 0.4 and i < 28: B(a, 1500, 0.55)
            if accent or i in (8, 12, 22, 26): L(a, 360, 1.3 if accent else 0.6, 0.55 if accent else 0.35, pan=0.0)
            if i in (3, 4, 5, 20, 24, 25): I(a, rng.choice([3700, 4600, 5400]), 1.0)
        # 后半拍与拍内装饰（只在较长镜头里加；快切段不加，保持清晰）
        if 0.4 <= d < 0.9:
            mid = a + d / 2
            if A:
                if q % 2 == 0: D(mid, 0.5, 0.45, pitch=1.1)
                else: H(mid, 440, 0.8)
                H(a + d * 0.75, 520, 0.4) if q % 4 == 3 else None
                W(a + d * 0.2, 0.6, 0.18) if i in (7, 10, 14) else None
            else:
                Sx(mid, 40 if q % 2 == 0 else 47, 0.65)
                H(mid, 380, 0.45) if q % 4 == 3 else None
            q += 1
        elif d >= 0.9 and i != 36:
            hb = a + d / 2
            if i == 16:   # 擂鼓式加速（引入 There's 之后的切点）
                for k, tr in enumerate(np.linspace(a + 0.55 * d, b - 0.04, 9)): (D if A else B)(tr, 0.5, 0.35 + 0.05 * k) if A else B(tr, 1500, 0.3 + 0.04 * k)
            if A:
                D(hb, 0.8, 0.7); C(hb + d * 0.25, False, 0.55); D(hb + d * 0.25 + 0.01, 0.4, 0.4, pitch=1.2)
                W(a + d * 0.1, 0.7, 0.25)
            else:
                Sx(hb, 40, 0.8, 1.2); Sx(hb + d * 0.25, 47, 0.6); D(hb, 0.6, 0.55, pan=0, pitch=0.8)
            q = 0 if i in (2,) else q
    # 切点间的一点手绢/冰碎（对应每图轻微运动）：中后段每隔一拍一次，音量小
    for i in range(7, 28, 3):
        (W if A else I)(S[i] + 0.12, 0.35 if A else 1.0) if A else I(S[i] + 0.14, rng.choice([4800, 5600]), 0.8)
    # ---- 结尾 (S[36]=19.875，8拍) ----
    t0 = S[36]; u = (E[36] - S[36]) / 8
    D(t0, 2.0, 1.15, pan=0, pitch=0.9); L(t0, 480, 2.2, 1.0, 0.0); C(t0, True, 0.9 if A else 0.5)
    if A:
        for k, g in [(1, .55), (2, .6), (3, .5)]: D(t0 + k * u, 1.0, g)
        C(t0 + 2.5 * u, False, .5); D(t0 + 3.5 * u, .6, .5, pitch=1.2)
    else:
        Sx(t0 + 1.0 * u, 40, .9, 1.5); Sx(t0 + 2.0 * u, 47, .7, 1.5); Sx(t0 + 3.0 * u, 52, .6, 1.5)
        D(t0 + 2 * u, 1.0, .5, pan=0, pitch=0.8)
    # 4 拍后落在主音（收束）：大鼓 + 锣 + 冰碎
    te = t0 + 4 * u
    D(te, 2.0, 1.0, pan=0, pitch=0.85); L(te, 420 if A else 330, 2.2, 0.8, 0.0)
    for k, f in enumerate([4400, 5300, 6100, 4800]): I(te + 0.15 + 0.22 * k, f, 0.9)
    # ---- 低音持续音（宫/羽主音+五度，大鼓共鸣感）----
    dt = tt(DUR); f1, f2 = (hz(38), hz(45)) if A else (hz(40), hz(47))
    dr = np.sin(2 * np.pi * f1 * dt) + 0.5 * np.sin(2 * np.pi * f1 * 2 * dt) + 0.6 * np.sin(2 * np.pi * f2 * dt)
    dr *= np.interp(dt, [0, S[2] - .3, S[2], S[6], S[28], DUR], [0.0, 0.0, 0.08, 0.10, 0.12, 0.10])
    drm.add(dr, 0, 1.0, 0.0)
    # ---- 混合 ----
    rl, rr = reverb(wet, 2.2 if A else 3.0, 5200 if A else 3800, 3)
    pre = lambda b: b.L + b.R
    L_ = dry.L + drm.L * (1.0 if A else 1.3) + wnd.L + rl * (0.55 if A else 0.9)
    R_ = dry.R + drm.R * (1.0 if A else 1.3) + wnd.R + rr * (0.55 if A else 0.9)
    y = np.stack([L_[:N], R_[:N]], 1)
    y = signal.sosfilt(signal.butter(2, 10000 if A else 8000, 'lowpass', fs=SR, output='sos'), y, axis=0)
    y = signal.sosfilt(signal.butter(2, 30, 'highpass', fs=SR, output='sos'), y, axis=0)
    # 宏观力度曲线：引入弱 -> 逐步加密加强 -> 快切段最强 -> 结尾稳定
    kp = [(0, .85), (S[2] - .05, .85), (S[2], .78), (S[6], .8), (S[6] + .3, .9), (S[16], .95), (S[23], 1.0), (S[28], 1.12), (S[36], 1.18), (S[36] + 1.8, 1.0), (DUR, .9)]
    macro = np.interp(np.arange(N) / SR, [k[0] for k in kp], [k[1] for k in kp])
    y *= macro[:, None]
    # 首尾淡入淡出（余弦曲线，深淡入淡出）
    t = np.arange(N) / SR
    fi = np.clip(t / 0.9, 0, 1); fo = np.clip((DUR - t) / 1.7, 0, 1)
    y *= (np.sin(fi * np.pi / 2) ** 2 * np.sin(fo * np.pi / 2) ** 2)[:, None]
    return y

def _lufs(y):
    import subprocess, tempfile
    tmp = tempfile.mktemp(suffix='.wav'); sf.write(tmp, y, SR, subtype='FLOAT')
    out = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', tmp, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
    os.remove(tmp); return float(re.findall(r'I:\s+(-?[\d.]+) LUFS', out)[-1])
def _tp(y):  # 4倍过采样估计真峰值 (dBFS)
    up = signal.resample_poly(y, 4, 1, axis=0); return 20 * np.log10(np.abs(up).max() + 1e-12)
def _limit(y, th, ceil):
    a = np.abs(y); return np.where(a > th, np.sign(y) * (th + (ceil - th) * np.tanh((a - th) / (ceil - th))), y)
def finalize(y, target=-14.0, tp_max=-1.2):
    """线性增益到 -14 LUFS -> 软限幅；用过采样真峰值反馈调整天花板，使真峰值 <= tp_max"""
    ceil = 0.85
    for it in range(8):
        y = y * 10 ** ((target - _lufs(y)) / 20)
        y = _limit(y, ceil * 0.7, ceil)
        tp = _tp(y)
        if tp > tp_max: ceil *= 10 ** ((tp_max - tp) / 20) * 0.995
        elif abs(_lufs(y) - target) < 0.15: break
    return y

if __name__ == '__main__':
    styles = sys.argv[1:] or ['A', 'B']
    for s in styles:
        y = finalize(render(s))
        p = os.path.join(HERE, f'bgm_dongbei_v1{s}.wav')
        sf.write(p, y, SR, subtype='PCM_16'); print('wrote', p, y.shape, np.abs(y).max())
