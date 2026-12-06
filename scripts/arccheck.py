#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""弧线检测、圆拟合、相似变换对位与叠线可视化。

用法：
  python scripts/arccheck.py path/to/frame.png
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import load_config, resolve

CFG = load_config()
_ARC = CFG["arc"]
_TPATH = resolve(CFG, "arc_template")
if _TPATH.exists():
    T = json.loads(_TPATH.read_text(encoding="utf-8"))
else:
    T = {
        "W": CFG["project"]["width"],
        "H": CFG["project"]["height"],
        "cx": _ARC["cx"],
        "cy": _ARC["cy"],
        "R": _ARC["R"],
    }
W, H, CX, CY, R = T["W"], T["H"], T["cx"], T["cy"], T["R"]
_DET = _ARC.get("detect", {})
_FIT = _ARC.get("fit", {})
_ALN = _ARC.get("align", {})


def tmpl_y(x):
    return CY - np.sqrt(np.maximum(R ** 2 - (x - CX) ** 2, 1))


def detect(img, win=None, sig=None, step=None):
    win = _DET.get("win", 300) if win is None else win
    sig = _DET.get("sig", 220.0) if sig is None else sig
    step = _DET.get("step", 8) if step is None else step
    x0, x1 = _DET.get("x_range", [40, 1881])
    lab = cv2.cvtColor(cv2.GaussianBlur(img, (0, 0), 5), cv2.COLOR_BGR2LAB).astype(np.float32)
    gy = sum(np.abs(cv2.Sobel(lab[:, :, c], cv2.CV_32F, 0, 1, ksize=5)) * w for c, w in ((0, 1.0), (1, 0.6), (2, 0.6)))
    xs = np.arange(x0, x1, step)
    n = len(xs)
    rows = np.arange(-win, win + 1)
    sc = np.full((n, len(rows)), -9.0, np.float32)
    for a, x in enumerate(xs):
        yt = int(tmpl_y(x))
        ys = np.clip(yt + rows, 3, H - 4)
        col = gy[ys, max(x - 6, 0):x + 7].mean(1)
        col = col / (np.percentile(col, 99) + 1e-6)
        sc[a] = np.minimum(col, 1.5) - 0.6 * (np.abs(rows) / sig) ** 2
    D = np.zeros_like(sc)
    P = np.zeros(sc.shape, np.int32)
    D[0] = sc[0]
    K = 6
    pen = 0.02
    for a in range(1, n):
        best = np.full(len(rows), -1e9, np.float32)
        arg = np.zeros(len(rows), np.int32)
        for d in range(-K, K + 1):
            sh = np.roll(D[a - 1], d)
            if d > 0:
                sh[:d] = -1e9
            elif d < 0:
                sh[d:] = -1e9
            v = sh - pen * abs(d)
            m = v > best
            best[m] = v[m]
            arg[m] = (np.arange(len(rows)) - d)[m]
        D[a] = best + sc[a]
        P[a] = arg
    k = int(np.argmax(D[-1]))
    path = [k]
    for a in range(n - 1, 0, -1):
        k = P[a, k]
        path.append(k)
    path = path[::-1]
    ys = np.array([int(tmpl_y(x)) + rows[k] for x, k in zip(xs, path)], float)
    sx0, sx1 = _DET.get("select_x", [100, 1820])
    sel = (xs >= sx0) & (xs <= sx1)
    return np.c_[xs[sel], ys[sel]]


def fit(pts):
    rng = np.random.default_rng(1)
    best = None
    pts = pts[::5]
    r_min = _FIT.get("r_min", 700)
    r_max = _FIT.get("r_max", 3500)
    cx_slack = _FIT.get("cx_slack", 400)
    for _ in range(3000):
        s = pts[rng.choice(len(pts), 3, replace=False)]
        A = np.c_[2 * s[:, 0], 2 * s[:, 1], np.ones(3)]
        try:
            c = np.linalg.solve(A, (s ** 2).sum(1))
        except np.linalg.LinAlgError:
            continue
        r = np.sqrt(max(c[2] + c[0] ** 2 + c[1] ** 2, 0))
        if not (r_min < r < r_max and abs(c[0] - CX) < cx_slack):
            continue
        d = np.abs(np.hypot(pts[:, 0] - c[0], pts[:, 1] - c[1]) - r)
        n = (d < 9).sum()
        if best is None or n > best[0]:
            best = (n, c, r, d < 9)
    if best is None:
        return None
    p = pts[best[3]]
    A = np.c_[2 * p[:, 0], 2 * p[:, 1], np.ones(len(p))]
    c = np.linalg.lstsq(A, (p ** 2).sum(1), rcond=None)[0]
    r = np.sqrt(c[2] + c[0] ** 2 + c[1] ** 2)
    return c[0], c[1], r, best[0] / len(pts)


def metrics(img):
    pts = detect(img)
    if len(pts) < 10:
        return None
    dev = pts[:, 1] - tmpl_y(pts[:, 0])
    out = dict(
        n=len(pts),
        median_abs_dev=float(np.median(np.abs(dev))),
        median_dev=float(np.median(dev)),
        max_dev=float(np.max(np.abs(dev))),
    )
    f = fit(pts)
    if f:
        cx, cy, r, inl = f
        out.update(
            fit_cx=float(cx),
            fit_R=float(r),
            fit_crest_y=float(cy - r),
            inlier=float(inl),
            crest_dev=float(cy - r - (CY - R)),
            R_ratio=float(r / R),
        )
    return out, pts


def align(img, m):
    k_min = _ALN.get("k_min", 0.88)
    k_max = _ALN.get("k_max", 1.30)
    k = float(np.clip(R / m["fit_R"], k_min, k_max))
    cxs, cys = m["fit_cx"], m["fit_crest_y"]
    tx = CX - k * cxs
    ty = (CY - R) - k * cys
    M = np.float32([[k, 0, tx], [0, k, ty]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), k, tx, ty


def draw(img, pts=None):
    o = img.copy()
    xs = np.arange(0, W, 8)
    cv2.polylines(o, [np.c_[xs, tmpl_y(xs)].astype(np.int32)], False, (0, 0, 255), 3, cv2.LINE_AA)
    if pts is not None:
        for x, y in pts:
            cv2.circle(o, (int(x), int(y)), 6, (0, 255, 0), -1)
    return o


def accepted(m, cfg=None):
    acc = (cfg or CFG)["arc"]["accept"]
    lo, hi = acc["tol_R_ratio"]
    return (
        m.get("median_abs_dev", 999) <= acc["tol_median_px"]
        and abs(m.get("crest_dev", 999)) <= acc["tol_crest_px"]
        and lo <= m.get("R_ratio", 9) <= hi
    )


if __name__ == "__main__":
    im = cv2.resize(cv2.imread(sys.argv[1]), (W, H), interpolation=cv2.INTER_AREA)
    r = metrics(im)
    print(r[0] if r else None)
