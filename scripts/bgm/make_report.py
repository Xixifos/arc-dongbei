#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, numpy as np, soundfile as sf
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from project import load_config, resolve
_CFG = load_config()
H = str(resolve(_CFG, "mix_dir")); SR = _CFG.get("bgm", {}).get("sr", 44100)
J = json.load(open(f'{H}/mix_nodes.json')); nodes = J['nodes']; V = json.load(open(f'{H}/verify_mix.json'))
SRC = {'dagu_center_soft': 'Freesound 856550 sazanami12 (CC0)', 'dagu_center_loud': 'Freesound 856549 sazanami12 (CC0)',
       'suona_flutter_E6': 'Freesound 514114 jiemojiemo (CC0)', 'suona_slide_E6': 'Freesound 514114 jiemojiemo (CC0)', 'suona_hold_D6': 'Freesound 514114 jiemojiemo (CC0, 降2半音)', 'suona_full_E6': 'Freesound 514114 jiemojiemo (CC0)',
       'gong_hit': 'Wikimedia Commons / Freesound 240382 the_very_Real_Horst (CC0)'}
def src(s): return SRC.get(s) or ('Freesound 721267 claywh 三味线 (CC0, +2半音)' if s.startswith('sanxian') else 'Freesound 182504 swiftoid (CC0)' if s.startswith('hoof') else s)
# ---- 节点表 ----
vm = {}
for n in V['mix_orig_plus_v1']: vm[(n['t_node'], n['inst'])] = n
L = ['# 节点表（mix_orig_plus_v1；drumonly 版只含“大鼓”行）\n', '“切点”=画面切点；“落点”=叠加乐器起音实际时刻（已吸附到底曲该击的起音，限制在切点附近）；“起音偏移”=叠加乐器起音相对切点(ms)。\n',
     '|切点(s)|落点(s)|乐器|素材(来源/授权)|峰值电平(dB)|起音偏移(ms)|底曲该点军鼓频段(1-6k)峰值变化(dB)|作用|', '|-|-|-|-|-|-|-|-|']
for n in nodes:
    v = vm.get((n['t'], n['inst'])); off = '—' if (v is None or v['overlay_onset_offset_ms'] is None) else f"{v['overlay_onset_offset_ms']:+.1f}"
    sn = '—' if v is None else f"{v['snare_band_peak_change_dB']:+.2f}"
    L.append(f"|{n['cut']:.3f}|{n['t']:.3f}|{n['inst']}|{n['sample']} — {src(n['sample'])}|{n['g']}|{off}|{sn}|{n['note']}|")
open(f'{H}/节点表.md', 'w', encoding='utf-8').write('\n'.join(L) + '\n')
# ---- 对照图 ----
ref, _ = sf.read(str(resolve(_CFG, 'audio'))); mix, _ = sf.read(f'{H}/mix_orig_plus_v1.wav'); dm, _ = sf.read(f'{H}/mix_orig_plus_drumonly.wav')
W, Hh = 2400, 1000; im = Image.new('RGB', (W, Hh), (18, 20, 28)); d = ImageDraw.Draw(im); F = ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc', 22); x0, x1 = 90, W - 30; DUR = len(ref) / SR; px = lambda t: x0 + (x1 - x0) * t / DUR
COL = {'大鼓': (255, 120, 60), '唢呐': (255, 230, 80), '三味线(三弦近亲)': (110, 230, 140), '锣': (200, 140, 255), '马蹄': (120, 200, 255)}
def wave(y, cy, ah, col):
    m = y.mean(1); n = len(m); B = x1 - x0
    for i in range(B):
        seg = m[int(i * n / B):int((i + 1) * n / B)]; d.line([(x0 + i, cy - seg.max() * ah), (x0 + i, cy - seg.min() * ah)], fill=col)
wave(ref, 190, 150, (130, 150, 175)); wave(mix, 460, 150, (110, 190, 255))
d.text((10, 30), '底曲', fill=(255, 255, 255), font=F); d.text((10, 300), '叠加后 mix_orig_plus_v1 (-15.1 LUFS)', fill=(255, 255, 255), font=F)
cuts = sorted({n['cut'] for n in nodes if n['kind'] == 'cut'})
for c in np.array(json.load(open('/tmp/ref_tr.json')))[:, 0]: d.line([(px(c), 40), (px(c), 640)], fill=(90, 50, 50))
lanes = list(COL); ly0 = 680
for k, nm in enumerate(lanes):
    y = ly0 + k * 52; d.text((10, y + 10), nm[:4], fill=COL[nm], font=F); d.line([(x0, y + 26), (x1, y + 26)], fill=(50, 50, 60))
    for n in nodes:
        if n['inst'] != nm: continue
        if n['sample'] == 'suona_full_E6': d.rectangle([px(n['t']), y + 8, px(n['t'] + 3.75), y + 44], outline=COL[nm], fill=(90, 80, 20))
        elif nm == '锣': d.rectangle([px(n['t']), y + 8, px(n['t']) + 6, y + 44], fill=COL[nm])
        else:
            h = 36 if 'loud' in n['sample'] else 22; d.rectangle([px(n['t']) - 3, y + 44 - h, px(n['t']) + 3, y + 44], fill=COL[nm])
for t in range(0, 25, 2): d.text((px(t) - 8, 960), f'{t}s', fill=(180, 180, 180), font=F)
d.text((x0 + 600, 5), '暗红线=底曲各击起音(35个切点附近)；色块=叠加节点(高=重击/矮=轻击)', fill=(220, 220, 220), font=F)
im.save(f'{H}/mix_对照图.png'); print('ok')
