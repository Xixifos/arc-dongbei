#!/usr/bin/env python3
import os, json, sys, numpy as np, soundfile as sf, librosa
from scipy import signal
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from project import load_config, resolve
_CFG = load_config()
H = str(resolve(_CFG, "mix_dir")); SR = _CFG.get("bgm", {}).get("sr", 44100)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mix_orig_plus as M
nodes = json.load(open(f'{H}/mix_nodes.json'))['nodes']
ref, _ = sf.read(str(resolve(_CFG, "audio"))); out = {}
def band_env(x, lo, hi):
    sos = signal.butter(4, [lo, hi], 'bandpass', fs=SR, output='sos'); y = signal.sosfilt(sos, x)
    return np.abs(signal.hilbert(y))
def env_smooth(e, ms=2): k = max(1, int(ms * SR / 1000)); return np.convolve(e, np.ones(k) / k, 'same')
def analyze(name, sel):
    mix, _ = sf.read(f'{H}/{name}.wav'); ov = np.load(os.path.join(H, f'{name}_overlay.npy'))
    m = mix.mean(1); o = ov.mean(1); mix_g = m - o       # 近似=底曲×增益(限幅前)
    lo_m = env_smooth(band_env(m, 30, 200)); lo_r = env_smooth(band_env(mix_g, 30, 200))
    sn_m = env_smooth(band_env(m, 1000, 6000)); sn_r = env_smooth(band_env(mix_g, 1000, 6000)); sn_o = env_smooth(band_env(o, 1000, 6000))
    rows = []
    for n in nodes:
        if n['inst'] not in sel or n['kind'] == 'off': continue
        c = n['cut']; a, b = int((c - .03) * SR), int((c + .06) * SR); p0 = int((c - .2) * SR); p1 = int((c - .04) * SR)
        st = M.render_node(n).mean(0)[int((c - .1) * SR):int((c + .6) * SR)]; e = env_smooth(np.abs(st), 1.5)
        if n['kind'] == 'build': t_on = c + 1.207 / (2 ** (-0.26 / 12)) * 0 + 0.0; k = 0   # 花舌起点；长音点见 build_note
        else:
            k = np.argmax(e > 0.10 * e.max()); t_on = c - .1 + k / SR
        r = dict(t=c, t_node=n['t'], snap_ms=n.get('snap_ms'), ref_tr_ms=n.get('ref_transient_ms'), inst=n['inst'], sample=n['sample'], kind=n['kind'])
        r['overlay_onset_offset_ms'] = round((t_on - c) * 1000, 1) if n['kind'] != 'build' else None
        sn_before = sn_r[a:b].max(); sn_after = sn_m[a:b].max(); pre_b = sn_r[p0:p1].mean() + 1e-9; pre_a = sn_m[p0:p1].mean() + 1e-9
        r['snare_band_peak_change_dB'] = round(20 * np.log10(sn_after / sn_before), 2)
        r['snare_crest_before_dB'] = round(20 * np.log10(sn_before / pre_b), 1); r['snare_crest_after_dB'] = round(20 * np.log10(sn_after / pre_a), 1)
        r['overlay_vs_ref_in_snare_band_dB'] = round(20 * np.log10((sn_o[a:b].max() + 1e-9) / sn_before), 1)
        lb = lo_r[a:b].max(); la = lo_m[a:b].max(); r['low_band_before_after_dB'] = [round(20 * np.log10(lb + 1e-9), 1), round(20 * np.log10(la + 1e-9), 1)]
        rows.append(r)
    # 整体起音：mix 上 librosa 检测，每个 cut 类节点最近起音与底曲起音偏移
    y_m = librosa.effects.percussive(m.astype(np.float32), margin=2.0); env_m = librosa.onset.onset_strength(y=y_m, sr=SR, hop_length=64, aggregate=np.median, fmax=8000)
    on_m = librosa.onset.onset_detect(onset_envelope=env_m, sr=SR, hop_length=64, units='time', delta=0.12, wait=int(0.04 * SR / 64), pre_max=int(.02 * SR / 64), post_max=int(.02 * SR / 64))
    y_r = librosa.effects.percussive(mix_g.astype(np.float32), margin=2.0); env_r = librosa.onset.onset_strength(y=y_r, sr=SR, hop_length=64, aggregate=np.median, fmax=8000)
    on_r = librosa.onset.onset_detect(onset_envelope=env_r, sr=SR, hop_length=64, units='time', delta=0.12, wait=int(0.04 * SR / 64), pre_max=int(.02 * SR / 64), post_max=int(.02 * SR / 64))
    for r in rows:
        r['mix_nearest_onset_ms'] = round(float((on_m[np.argmin(abs(on_m - r['t']))] - r['t']) * 1000), 1); r['ref_nearest_onset_ms'] = round(float((on_r[np.argmin(abs(on_r - r['t']))] - r['t']) * 1000), 1)
    return rows, len(on_r), len(on_m)
res = {}
for name, sel in [('mix_orig_plus_v1', ('大鼓', '唢呐', '三味线(三弦近亲)', '锣', '马蹄')), ('mix_orig_plus_drumonly', ('大鼓',))]:
    res[name], nr, nm = analyze(name, sel); print(name, 'onsets ref->mix', nr, nm)
json.dump(res, open(f'{H}/verify_mix.json', 'w'), ensure_ascii=False, indent=1)
for name in res:
    print('==', name)
    rows = res[name]
    for r in rows:
        print(r['t'], r['inst'][:3], r['sample'][:22].ljust(22), 'on%s' % r['overlay_onset_offset_ms'], 'snareΔ%+5.2f' % r['snare_band_peak_change_dB'], 'crest %4.1f→%4.1f' % (r['snare_crest_before_dB'], r['snare_crest_after_dB']), 'ov/ref(snare) %5.1f' % r['overlay_vs_ref_in_snare_band_dB'], 'mixOn %+5.1f refOn %+5.1f' % (r['mix_nearest_onset_ms'], r['ref_nearest_onset_ms']), 'low', r['low_band_before_after_dB'])
