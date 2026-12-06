#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""定位仓库根目录并加载 config/config.yaml、config/shots.json。"""
from __future__ import annotations

import json
import os
from pathlib import Path

try:
    import yaml
except ImportError as e:  # pragma: no cover
    raise SystemExit("请先安装 PyYAML：pip install PyYAML") from e

_ROOT_ENV = "ARC_DONGBEI_ROOT"


def repo_root() -> Path:
    env = os.environ.get(_ROOT_ENV)
    if env:
        return Path(env).resolve()
    return Path(__file__).resolve().parent.parent


def load_config() -> dict:
    root = repo_root()
    path = root / "config" / "config.yaml"
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    cfg["_root"] = root
    return cfg


def load_shots(cfg=None) -> dict:
    cfg = cfg or load_config()
    path = resolve(cfg, "shots")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def resolve(cfg: dict, key: str) -> Path:
    """把 paths 里的相对路径解析为仓库根下的绝对路径。"""
    rel = cfg["paths"][key]
    p = Path(rel)
    if p.is_absolute():
        return p
    return cfg["_root"] / p


def first_existing(paths) -> str:
    for p in paths:
        if p and Path(p).exists():
            return str(p)
    return str(paths[0]) if paths else ""


def font_path(cfg: dict, kind: str) -> str:
    fonts = cfg["subtitle"]["fonts"]
    entry = fonts[kind]
    if isinstance(entry, list):
        return first_existing(entry)
    return first_existing([entry])


def shot_cut_frames(shots_doc: dict) -> list:
    fps = shots_doc.get("fps", 24)
    shots = shots_doc["shots"]
    cuts = [round(s["start"] * fps) for s in shots]
    last = shots_doc.get("total_frames")
    if last is None:
        last = round(shots[-1]["end"] * fps)
    cuts.append(int(last))
    return cuts


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path
