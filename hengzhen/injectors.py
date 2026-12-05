# -*- coding: utf-8 -*-
"""衡真反路注入器：D1–D8 八类缺陷预埋（机制本身要被验）。

参数与 2026-12-06 反路预埋缺陷拦截实验留档一致（seed=20261206，
比例 5%/10%/20%）。注入只改内存副本，不落盘、不污染原数据。

D1 时间戳非单调   D2 节拍抖动     D3 关节越界     D4 NaN
D5 完全重复帧     D6 字段缺失     D7 动作篡改     D8 动作与状态同步伪造

D8 是设计边界实证：action 与 state 同步加同一偏移（域内），
物理检查全部不可见——印证「物理检查只保文件内部质量、
防伪靠源头锚」的分工，不说绝对防假。
"""
from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd

from . import config as C
from .checkers import _episode_slices, _state_matrix


def _prev_row(df: pd.DataFrame, rows: np.ndarray, i: int) -> int:
    pos = list(rows).index(i)
    return rows[pos - 1]


def _pick(rng: np.random.Generator, rows: np.ndarray, rate: float) -> np.ndarray:
    """按帧序升序选取注入帧（链式注入，消除注入碰撞伪影：
    2026-12-06 留档实验 D1/D2/D5 不足百即源于未排序注入的碰撞，非检查器漏检）。"""
    k = max(1, int(len(rows) * rate))
    return np.sort(rng.choice(rows[1:], size=min(k, len(rows) - 1), replace=False))


def inj_nonmono(df, eps, rng, rate):
    picked = set()
    for _, rows in eps:
        idx = _pick(rng, rows, rate)
        for i in idx:
            prev = _prev_row(df, rows, i)
            df.loc[i, C.COL_TS] = df.at[prev, C.COL_TS] - 1e-3
        picked.update(idx.tolist())
    return picked


def inj_jitter(df, eps, rng, rate):
    picked = set()
    for _, rows in eps:
        idx = _pick(rng, rows, rate)
        for i in idx:
            prev = _prev_row(df, rows, i)
            df.loc[i, C.COL_TS] = df.at[prev, C.COL_TS] + (
                2.0 / C.EXPECTED_RATE_HZ if rng.random() < 0.5 else 0.5 / C.EXPECTED_RATE_HZ)
        picked.update(idx.tolist())
    return picked


def inj_range(df, eps, rng, rate):
    n = len(df)
    idx = rng.choice(n, size=int(n * rate), replace=False)
    for i in idx:
        v = np.asarray(df.at[i, C.COL_STATE], dtype=float).copy()
        v[rng.integers(len(v))] = C.RANGE_LIMIT_RAD + 0.1
        df.at[i, C.COL_STATE] = v
    return set(idx.tolist())


def inj_nan(df, eps, rng, rate):
    n = len(df)
    idx = rng.choice(n, size=int(n * rate), replace=False)
    for i in idx:
        v = np.asarray(df.at[i, C.COL_STATE], dtype=float).copy()
        v[rng.integers(len(v))] = np.nan
        df.at[i, C.COL_STATE] = v
    return set(idx.tolist())


def inj_dup(df, eps, rng, rate):
    picked = set()
    for _, rows in eps:
        idx = _pick(rng, rows, rate)
        for i in idx:
            prev = _prev_row(df, rows, i)
            df.at[i, C.COL_STATE] = df.at[prev, C.COL_STATE]
        picked.update(idx.tolist())
    return picked


def inj_field(df, eps, rng, rate):
    n = len(df)
    idx = rng.choice(n, size=int(n * rate), replace=False)
    for i in idx:
        df.at[i, C.TEXT_FIELDS[0]] = ""
    return set(idx.tolist())


def inj_track(df, eps, rng, rate):
    n = len(df)
    idx = rng.choice(n, size=int(n * rate), replace=False)
    for i in idx:
        v = np.asarray(df.at[i, C.COL_ACTION], dtype=float).copy()
        v[rng.integers(len(v))] += 0.5
        df.at[i, C.COL_ACTION] = v
    return set(idx.tolist())


def inj_sync_forge(df, eps, rng, rate, shift: float = 0.2):
    """D8：action 与 state 同步加同一偏移（14 关节全改，保持在数值域内）。"""
    n = len(df)
    idx = rng.choice(n, size=int(n * rate), replace=False)
    for i in idx:
        s = np.asarray(df.at[i, C.COL_STATE], dtype=float) + shift
        a = np.asarray(df.at[i, C.COL_ACTION], dtype=float) + shift
        df.at[i, C.COL_STATE] = s
        df.at[i, C.COL_ACTION] = a
    return set(idx.tolist())


INJECTORS: dict[str, Callable] = {
    "D1时间戳非单调": inj_nonmono,
    "D2节拍抖动": inj_jitter,
    "D3关节越界": inj_range,
    "D4NaN": inj_nan,
    "D5完全重复帧": inj_dup,
    "D6字段缺失": inj_field,
    "D7动作篡改": inj_track,
    "D8同步伪造": inj_sync_forge,
}

# 每类缺陷的「应然拦截」检查（机制设计上的第一责任检查）
EXPECTED = {
    "D1时间戳非单调": "时间戳单调",
    "D2节拍抖动": "节拍",
    "D3关节越界": "数值域",
    "D4NaN": "NaN",
    "D5完全重复帧": "去重",
    "D6字段缺失": "字段完备",
    "D7动作篡改": "动作一致",
    "D8同步伪造": None,  # 设计边界：预期 0 检出
}


def inject(df: pd.DataFrame, defect: str, rate: float, seed: int = C.DEFAULT_SEED):
    """在内存副本上注入缺陷，返回 (注入后副本, 被注入行号集合)。"""
    if defect not in INJECTORS:
        raise KeyError(f"未知缺陷类 {defect}，可选：{sorted(INJECTORS)}")
    d = df.copy(deep=True)
    rng = np.random.default_rng(seed)
    eps = _episode_slices(d, C.COL_TS, C.COL_EP)
    picked = INJECTORS[defect](d, eps, rng, rate)
    return d, picked
