#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每镜：读生成视频 -> 变速取帧 -> 逐帧弧线复锁（相对首帧）-> 局部动作自检 -> 输出 proc/sNN.mp4。

用法：
  python scripts/process_shot.py            # 处理 config/shots.json 中全部镜头
  python scripts/process_shot.py 10 24 28   # 只处理指定镜头
"""
import json
import sys
import subprocess
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import load_config, load_shots, resolve, ensure_dir
from arccheck import detect, metrics, tmpl_y, W, H, CFG as _CFG

CFG = load_config()
PROC = CFG["process"]
B = CFG["_root"]
shots_doc = load_shots(CFG)
shots = shots_doc["shots"]
FPS = shots_doc.get("fps", CFG["project"]["fps"])
mp_path = resolve(CFG, "clip_map")
cfg_path = resolve(CFG, "clip_cfg")
mp = dict(l.split() for l in open(mp_path, encoding="utf-8") if l.strip() and not l.startswith("#")) if mp_path.exists() else {}
cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}


def frames_of(k):
    if k not in mp:
        raise SystemExit(f"data/clip_map.txt 中没有 {k}。每行格式：s01 path/to/generated.mp4")
    cap = cv2.VideoCapture(mp[k])
    fs = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        fs.append(cv2.resize(f, (W, H), interpolation=cv2.INTER_AREA))
    cap.release()
    if not fs:
        raise SystemExit(f"无法读取视频：{mp[k]}")
    return fs


band = np.zeros((H, W), np.uint8)
xs = np.arange(W)
ys = tmpl_y(xs).astype(int)
for x, y in zip(xs, ys):
    band[max(0, y - 30):y + 30, x] = 1


def local_change(a, b):
    ga = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY)
    gb = cv2.cvtColor(b, cv2.COLOR_BGR2GRAY)
    sa = cv2.resize(ga, (960, 540))
    sb = cv2.resize(gb, (960, 540))
    orb = cv2.ORB_create(3000)
    k1, d1 = orb.detectAndCompute(sa, None)
    k2, d2 = orb.detectAndCompute(sb, None)
    M = None
    if d1 is not None and d2 is not None and len(k1) > 20 and len(k2) > 20:
        m = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(d1, d2)
        if len(m) > 20:
            p1 = np.float32([k1[x.queryIdx].pt for x in m])
            p2 = np.float32([k2[x.trainIdx].pt for x in m])
            M, _ = cv2.estimateAffinePartial2D(p1, p2, ransacReprojThreshold=2)
    if M is None:
        M = np.float32([[1, 0, 0], [0, 1, 0]])
    wa = cv2.warpAffine(sa, M, (960, 540), borderMode=cv2.BORDER_REPLICATE)
    bd = cv2.resize(band, (960, 540))
    thr = PROC.get("gray_diff", 18)
    raw = (cv2.absdiff(sa, sb) > thr) & (bd == 0)
    res = (cv2.absdiff(wa, sb) > thr) & (bd == 0)
    g = dict(scale=float(np.hypot(M[0, 0], M[1, 0])), tx=float(M[0, 2] * 2), ty=float(M[1, 2] * 2))
    return float(raw.mean()), float(res.mean()), g


def run(no):
    k = f"s{no:02d}"
    s = shots[no - 1]
    a = round(s["start"] * FPS)
    b = round(s["end"] * FPS)
    N = b - a
    c = cfg.get(k, {})
    fs = frames_of(k)
    M = len(fs)
    off = c.get("offset", 0)
    cap = PROC.get("default_speed_cap", 2.2)
    sp = c.get("speed", min(cap, max(1.0, (M - 1 - off) / max(N - 1, 1))))
    idx = [min(M - 1, int(round(off + i * sp))) for i in range(N)]
    p0 = detect(fs[idx[0]])
    dys = []
    for i in idx:
        p = detect(fs[i])
        d = p[:, 1] - p0[:, 1]
        dys.append(float(np.median(d)))
    dys = np.array(dys)
    raw = dys.copy()
    jump = PROC.get("relock_jump_px", 25)
    bad = np.abs(dys) > jump
    if bad.all():
        dys[:] = 0
    elif bad.any():
        g = np.arange(len(dys))
        dys[bad] = np.interp(g[bad], g[~bad], dys[~bad])
    clip = PROC.get("relock_clip_px", 20)
    dys = np.clip(dys, -clip, clip)
    smw = PROC.get("relock_smooth", 5)
    if N >= smw and smw >= 3:
        pad = smw // 2
        sm = np.convolve(np.pad(dys, pad, mode="edge"), np.ones(smw) / smw, "valid")
    else:
        sm = dys
    relock = not c.get("no_relock", False)
    out = []
    apply_px = PROC.get("relock_apply_px", 1.5)
    for j, i in enumerate(idx):
        f = fs[i]
        dy = -sm[j] if relock else 0.0
        if abs(dy) > apply_px:
            z = 1 + min(0.04, abs(dy) * 2.2 / H)
            Mx = np.float32([[z, 0, W / 2 * (1 - z)], [0, z, (tmpl_y(960)) * (1 - z) + dy]])
            f = cv2.warpAffine(f, Mx, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        out.append(f)
    if c.get("sky_lock"):
        kdir = resolve(CFG, "keyframes_dir")
        cands = list(kdir.glob(f"{k}_*.png"))
        if not cands:
            raise SystemExit(f"sky_lock 需要 {kdir}/{k}_*.png")
        kf = cv2.imread(str(cands[0]))
        pk = detect(kf)
        ey = np.interp(np.arange(W), pk[:, 0], pk[:, 1]) - c.get("sky_margin", 12)
        yy = np.arange(H)[:, None]
        m = np.clip((ey[None, :] - yy) / 10.0, 0, 1)[..., None].astype(np.float32)
        out = [(f * (1 - m) + kf * m).astype(np.uint8) for f in out]
    per = []
    for j in sorted(set([0, N // 2, N - 1])):
        r = metrics(out[j])
        m = r[0] if r else {}
        per.append(dict(frame=a + j, median_abs_dev=m.get("median_abs_dev"), crest_dev=m.get("crest_dev"), R_ratio=m.get("R_ratio")))
    lc_mid = local_change(out[0], out[N // 2])
    lc_end = local_change(out[0], out[-1])
    drift = []
    for j in range(0, N, max(1, N // 8)):
        p = detect(out[j])
        drift.append(float(np.median(p[:, 1] - detect(out[0])[:, 1])))
    qc_dir = ensure_dir(resolve(CFG, "work_qc"))
    q = dict(
        shot=k, frames=[a, b], src_frames=M, speed=sp, offset=off,
        src_idx=[idx[0], idx[-1]],
        raw_dy=[round(x, 1) for x in raw.tolist()],
        used_dy=[round(float(x), 1) for x in sm],
        relock=relock, arc=per, drift_after=drift, local_mid=lc_mid, local_end=lc_end,
    )
    (qc_dir / f"{k}.json").write_text(json.dumps(q, ensure_ascii=False, indent=1), encoding="utf-8")
    proc_dir = ensure_dir(resolve(CFG, "clips_proc"))
    crf = str(PROC.get("ffmpeg_crf", 12))
    pr = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-crf", crf, "-preset", "fast", "-pix_fmt", "yuv420p",
         str(proc_dir / f"{k}.mp4")],
        stdin=subprocess.PIPE,
    )
    for f in out:
        pr.stdin.write(f.tobytes())
    pr.stdin.close()
    pr.wait()
    th = [out[0], out[N // 2], out[-1]]
    cv2.imwrite(str(qc_dir / f"{k}_fml.jpg"), np.hstack([cv2.resize(t, (480, 270)) for t in th]))
    print(k, N, "sp", round(sp, 2), "maxdy", round(float(np.abs(dys).max()), 1), "loc", round(lc_end[1], 3), flush=True)


if __name__ == "__main__":
    from multiprocessing import Pool
    nos = [int(x) for x in sys.argv[1:]] or [s["no"] for s in shots]
    workers = min(PROC.get("pool_workers", 6), len(nos))
    with Pool(workers) as p:
        p.map(run, nos)
