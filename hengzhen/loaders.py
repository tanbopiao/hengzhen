# -*- coding: utf-8 -*-
"""衡真数据加载与出生留底（源头锚）。

出生留底：数据集指纹（文件哈希+帧数+schema）+ 来源登记
（来源/许可/信任基础）。物理检查只保文件内部质量，
真实性基于对来源的信任——留底就是把这信任记下来。
"""
from __future__ import annotations

import glob
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import config as C

DEFAULT_COLUMNS = [C.COL_TS, C.COL_EP, C.COL_FRAME, C.COL_STATE, C.COL_ACTION, *C.TEXT_FIELDS]


def _parquet_files(data_dir: str) -> list:
    """先平铺后递归：兼容扁平目录与 LeRobot chunk 子目录布局。"""
    files = sorted(glob.glob(str(Path(data_dir) / "*.parquet")))
    if not files:
        files = sorted(glob.glob(str(Path(data_dir) / "**" / "*.parquet"), recursive=True))
    return files


def load_parquet_dir(data_dir: str, columns=None) -> pd.DataFrame:
    """加载目录下全部 parquet，拼接为带 RangeIndex 的 DataFrame。"""
    columns = columns or DEFAULT_COLUMNS
    files = _parquet_files(data_dir)
    if not files:
        raise FileNotFoundError(f"{data_dir} 下未找到 parquet 文件")
    frames = []
    for f in files:
        d = pd.read_parquet(f, columns=columns)
        d[C.COL_STATE] = d[C.COL_STATE].apply(np.asarray)
        d[C.COL_ACTION] = d[C.COL_ACTION].apply(np.asarray)
        frames.append(d)
    return pd.concat(frames, ignore_index=True)


def fingerprint(data_dir: str) -> dict:
    """出生留底：文件哈希 + 帧数 + schema。"""
    files = _parquet_files(data_dir)
    h = hashlib.sha256()
    entries = []
    n_frames = 0
    schema = None
    for f in files:
        p = Path(f)
        fb = hashlib.sha256(p.read_bytes()).hexdigest()
        h.update(p.name.encode())
        h.update(fb.encode())
        d = pd.read_parquet(f)
        n_frames += len(d)
        sch = {c: str(t) for c, t in d.dtypes.items()}
        if schema is None:
            schema = sch
        entries.append({"file": p.name, "sha256": fb, "bytes": p.stat().st_size})
    return {
        "data_dir": str(data_dir),
        "files": entries,
        "dataset_sha256": h.hexdigest(),
        "frames": n_frames,
        "schema": schema,
    }


def provenance(source: str = "", license_note: str = "", trust_basis: str = "") -> dict:
    """来源登记：来源/许可/信任基础。真实性基于对来源的信任，留底备查。"""
    return {"来源": source, "许可": license_note, "信任基础": trust_basis}
