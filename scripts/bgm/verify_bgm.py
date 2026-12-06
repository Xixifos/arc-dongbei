import os, re, sys, subprocess, numpy as np, librosa, soundfile as sf, json
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from project import load_config, resolve
sys.path.insert(0, str(Path(__file__).resolve().parent))
from synth_bgm import CUTS, DUR, S, E
_CFG = load_config()
HERE = str(resolve(_CFG, "mix_dir"))
res = {}
def lufs(p):
    o = subprocess.run(['ffmpeg','-hide_banner','-nostats','-i',p,'-af','ebur128=peak=true','-f','null','-'],capture_output=True,text=True).stderr
    return float(re.findall(r'I:\s+(-?[\d.]+) LUFS',o)[-1]), float(re.findall(r'LRA:\s+(-?[\d.]+) LU',o)[-1]), float(re.findall(r'Peak:\s+(-?[\d.]+) dBFS',o)[-1])
def analyze(path):
    y, sr = sf.read(path); m = y.mean(1).astype(np.float32); hop = 64
    yp = librosa.effects.percussive(m, margin=2.0)
    env = librosa.onset.onset_strength(y=yp, sr=sr, hop_length=hop, aggregate=np.median, fmax=8000)
    # 峰值拾取：局部峰值（±30ms内最大）+ 绝对阈值
    on = librosa.onset.onset_detect(onset_envelope=env, sr=sr, hop_length=hop, units='time', backtrack=False, delta=0.15, wait=int(0.045*sr/hop), pre_max=int(0.02*sr/hop), post_max=int(0.02*sr/hop))
    on = np.array(on)
    # librosa 有固定帧延迟，以 t=0 附近的人工脉冲校准：直接用各峰与切点之差的中位数观察
    out = {}
    for tol in (0.05, 0.08):
        hit = [bool(np.any(np.abs(on - c) <= tol)) for c in CUTS]
        near = [bool(np.any(np.abs(CUTS - o) <= tol)) for o in on]
        out[f'tol{int(tol*1000)}'] = dict(cuts_with_transient=f'{sum(hit)}/{len(CUTS)}', cut_hit_ratio=round(sum(hit)/len(CUTS),3), onsets_total=len(on), onsets_near_cut_ratio=round(sum(near)/len(on),3))
    d = [(on[np.argmin(np.abs(on - c))] - c) * 1000 for c in CUTS]
    out['median_offset_ms'] = round(float(np.median(d)),1); out['p90_abs_offset_ms'] = round(float(np.percentile(np.abs(d),90)),1)
    miss = [round(c,3) for c,h in zip(CUTS,[bool(np.any(np.abs(on - c) <= 0.05)) for c in CUTS]) if not h]
    out['cuts_missed_50ms'] = miss
    # 0-2.292 无打击：该段内的起音数
    out['onsets_before_first_cut(<2.20s)'] = int(np.sum(on < 2.20))
    return y, on, env, out
def chart(name, y, on, env, path):
    W, H = 2400, 720; im = Image.new('RGB', (W, H), (18, 20, 28)); dr = ImageDraw.Draw(im)
    f = ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc', 22)
    x0, x1 = 60, W - 30; px = lambda t: x0 + (x1 - x0) * t / DUR
    m = y.mean(1); n = len(m); bins = x1 - x0
    # 波形
    cy, ah = 250, 150
    for i in range(bins):
        a, b = int(i * n / bins), int((i + 1) * n / bins); seg = m[a:b]
        dr.line([(x0 + i, cy - seg.max() * ah / 0.9), (x0 + i, cy - seg.min() * ah / 0.9)], fill=(120, 200, 255))
    # 切点线 + 起音
    for c in CUTS: dr.line([(px(c), 70), (px(c), 650)], fill=(255, 90, 90), width=1)
    for o in on: dr.polygon([(px(o) - 5, 600), (px(o) + 5, 600), (px(o), 585)], fill=(255, 220, 80))
    # 起音强度
    et = librosa.frames_to_time(np.arange(len(env)), sr=44100, hop_length=64); e = env / env.max()
    pts = [(px(t), 560 - v * 130) for t, v in zip(et[::4], e[::4])]; dr.line(pts, fill=(120, 255, 160), width=1)
    dr.text((x0, 12), f'{name}  波形(蓝) / 起音强度(绿) / 检出起音(黄▲) / 画面切点(红线, 35个)', fill=(255, 255, 255), font=f)
    for t in range(0, 25, 2): dr.text((px(t) - 8, 665), f'{t}s', fill=(180, 180, 180), font=f)
    dr.text((px(0.3), 330), '空旷长音+风(无律动)', fill=(255, 255, 255), font=f)
    im.save(path)
for s in ('A','B'):
    p = os.path.join(HERE, f'bgm_dongbei_v1{s}.wav'); y, on, env, o = analyze(p)
    o['loudness_LUFS_LRA_truepeak'] = lufs(p); o['duration_s'] = round(len(y)/44100,3); o['sample_peak'] = round(float(np.abs(y).max()),3)
    o['tail_rms_last_0.3s_dBFS'] = round(20*np.log10(np.sqrt(np.mean(y[-int(.3*44100):]**2))+1e-9),1)
    o['first_0.3s_rms_dBFS'] = round(20*np.log10(np.sqrt(np.mean(y[:int(.3*44100)]**2))+1e-9),1)
    res[s] = o; chart(f'v1{s}', y, on, env, os.path.join(HERE, f'bgm_dongbei_v1{s}_对照图.png'))
_base = str(resolve(_CFG, "audio"))
if os.path.exists(_base):
    res['base_LUFS_LRA_peak'] = lufs(_base)

json.dump(res, open(os.path.join(HERE,'verify_report.json'),'w'), ensure_ascii=False, indent=1); print(json.dumps(res, ensure_ascii=False, indent=1))
