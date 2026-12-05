# -*- coding: utf-8 -*-
"""衡真反路评估：注入→检查→拦截率与归因（机制本身要被验）。

双路判分：正路真数据跑基线，反路注入缺陷量拦截。
两个口径并列、如实报：
- 毛检出 detection_pct：被注入帧被任一检查命中（与 2026-12-06 留档实验同口径，
  含与正路原生命中的随机重叠）；
- 净检出 net_detection_pct：扣除正路基线本就命中的帧后的新增拦截
  （实验留档注记「正路原生拦截不计入」的严格化）。
D8 同步伪造的毛检出全部来自原生重叠，净检出 0——设计边界实证。
"""
from __future__ import annotations

import pandas as pd

from . import config as C
from .checkers import _episode_slices, run_all
from .injectors import EXPECTED, INJECTORS, inject


def _native_hits(df, eps, action_semantics):
    """正路基线各检查的命中行号集合。"""
    return {n: set(r.bad_rows) for n, r in run_all(df, eps, action_semantics=action_semantics).items()}


def evaluate_defect(df: pd.DataFrame, defect: str, rate: float,
                    seed: int = C.DEFAULT_SEED, action_semantics: str = "absolute-teleop",
                    native: dict | None = None) -> dict:
    """单类缺陷单比例评估：注入→全检→拦截率与归因。

    native 为正路基线命中集合（{检查名: set}）；提供时同时给出净检出口径。
    """
    d, injected = inject(df, defect, rate, seed)
    eps = _episode_slices(d, C.COL_TS, C.COL_EP)
    results = run_all(d, eps, action_semantics=action_semantics)
    hits = {name: set(r.bad_rows) for name, r in results.items()}
    caught_any = set().union(*hits.values()) if hits else set()
    inter = caught_any & injected
    first = EXPECTED[defect]

    out = {
        "defect": defect,
        "rate": rate,
        "injected": len(injected),
        "caught_any": len(inter),
        "detection_pct": round(len(inter) / len(injected) * 100, 2) if injected else None,
        "caught_by_expected": len(inter & hits.get(first, set())) if first else 0,
        "attribution": {c: len(inter & s) for c, s in hits.items() if inter & s},
    }
    if native is not None:
        native_union = set().union(*native.values()) if native else set()
        net = inter - native_union
        net_attr = {}
        for c, s in hits.items():
            n = len((s & injected) - native_union)
            if n:
                net_attr[c] = n
        out["net_caught"] = len(net)
        out["net_detection_pct"] = round(len(net) / len(injected) * 100, 2) if injected else None
        out["net_attribution"] = net_attr
        out["native_overlap"] = len(inter) - len(net)
    return out


def run_suite(df, defects=None, rates=None, seed: int = C.DEFAULT_SEED,
              action_semantics: str = "absolute-teleop") -> dict:
    """全量反路套件：基线 + 各缺陷各比例拦截率（毛/净双口径）。"""
    defects = list(defects or INJECTORS)
    rates = list(rates or C.DEFAULT_RATES)
    eps = _episode_slices(df, C.COL_TS, C.COL_EP)
    native = _native_hits(df, eps, action_semantics)
    baseline = {n: len(s) for n, s in native.items()}
    results = {}
    for dname in defects:
        results[dname] = {}
        for rate in rates:
            results[dname][f"rate_{rate}"] = evaluate_defect(
                df, dname, rate, seed=seed, action_semantics=action_semantics,
                native=native)
    return {
        "baseline_clean_hits": baseline,
        "seed": seed,
        "rates": rates,
        "results": results,
        "note": "毛检出与 2026-12-06 留档实验同口径（含原生重叠）；净检出扣除正路基线命中。"
                "D8 同步伪造净检出 0 属设计边界实证：物理检查只保文件内部质量，防伪靠源头锚。",
    }
