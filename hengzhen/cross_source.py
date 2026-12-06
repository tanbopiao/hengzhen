# -*- coding: utf-8 -*-
"""衡真跨源一致性检查：用冗余副本部分收窄 D8 同步伪造边界。

设计纪律（方向二，v0.3）：
- D8 同步伪造（action 与 state 同改）对单源检查不可见，是设计边界；
  跨源冗余让「部分同步伪造」可证伪：同一物理量在数据集中有多个副本
  （如 AgiBot v3.0 的关节位置既独立成列、又编入组合状态向量），
  只同步部分副本的伪造会在副本间留下不一致。
- 覆盖度如实标注：攻击者把全部副本一致改掉，跨源检查同样不可见——
  跨源收窄的是「漏改副本」的伪造，不说绝对防假；
- 映射不猜：组合向量与子特征的切片映射必须经数据实证（加载时抽样核验，
  零误差才声明），核验结果随适配留底可复算。
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import config as C
from .checkers import CheckResult, _episode_slices

# 片段映射：(子特征列名, 子特征起始维, 子特征结束维, 组合向量起始维)
# 组合向量切片 = [组合起始维 : 组合起始维 + (结束维-起始维)]


@dataclass
class CrossSourceGroup:
    """一组跨源冗余声明：组合向量列 ↔ 子特征列切片映射。"""

    name: str                       # 组名（进报告，可复算）
    combined_col: str               # 组合向量列
    parts: tuple                    # ((子列, 子起, 子止, 组合起), ...)
    tol: float = 1e-4               # 副本一致容忍
    note: str = ""

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "combined_col": self.combined_col,
            "parts": [list(p) for p in self.parts],
            "tol": self.tol,
            **({"note": self.note} if self.note else {}),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "CrossSourceGroup":
        return cls(
            name=d["name"], combined_col=d["combined_col"],
            parts=tuple(tuple(p) for p in d["parts"]),
            tol=d.get("tol", 1e-4), note=d.get("note", ""),
        )


# AgiBot World v3.0 已实证映射（2026-12-06 抽样 2000 帧零误差）：
# observation.state(20) = head[0:2] + joint[0:7] + effector[0:1]
#                        + joint[7:14] + effector[1:2] + waist[0:2]
# action(22) = 同构 + robot.velocity[0:2]
AGIBOT_V3_STATE = CrossSourceGroup(
    name="AgiBot v3.0 组合状态向量",
    combined_col="observation.state",
    parts=(
        ("observation.state.head.position", 0, 2, 0),
        ("observation.state.joint.position", 0, 7, 2),
        ("observation.state.effector.position", 0, 1, 9),
        ("observation.state.joint.position", 7, 14, 10),
        ("observation.state.effector.position", 1, 2, 17),
        ("observation.state.waist.position", 0, 2, 18),
    ),
    note="映射经真实数据实证（2026-12-06，2000 帧零误差）；加载时再次抽样核验。",
)
AGIBOT_V3_ACTION = CrossSourceGroup(
    name="AgiBot v3.0 组合动作向量",
    combined_col="action",
    parts=(
        ("action.head.position", 0, 2, 0),
        ("action.joint.position", 0, 7, 2),
        ("action.effector.position", 0, 1, 9),
        ("action.joint.position", 7, 14, 10),
        ("action.effector.position", 1, 2, 17),
        ("action.waist.position", 0, 2, 18),
        ("action.robot.velocity", 0, 2, 20),
    ),
    note="映射经真实数据实证（2026-12-06，2000 帧零误差）；加载时再次抽样核验。",
)


def _rebuild(df: pd.DataFrame, group: CrossSourceGroup) -> np.ndarray:
    """按映射从子特征重建组合向量。"""
    n = len(df)
    width = max(p[3] + (p[2] - p[1]) for p in group.parts)
    out = np.full((n, width), np.nan)
    for col, s, e, cstart in group.parts:
        mat = np.stack(df[col].to_numpy()).astype(float)
        out[:, cstart:cstart + (e - s)] = mat[:, s:e]
    return out


def verify_group(df: pd.DataFrame, group: CrossSourceGroup,
                 max_rows: int = 512) -> float:
    """抽样核验映射：返回组合向量与重建的最大绝对误差。"""
    sample = df.head(max_rows)
    combined = np.stack(sample[group.combined_col].to_numpy()).astype(float)
    rebuilt = _rebuild(sample, group)
    return float(np.abs(combined - rebuilt).max())


def chk_cross_source(df: pd.DataFrame, groups, eps=None,
                     tol: float | None = None) -> CheckResult:
    """跨源一致性：组合向量与子特征副本逐帧比对，不一致即命中。

    收窄 D8 的机理：D8 注入器只改关节独立列与动作列（COL_STATE/COL_ACTION），
    组合向量副本未同步——跨源检查对这类「部分同步伪造」可见。
    全副本一致伪造仍不可见，覆盖度如实标注（见 run_suite 注记）。
    """
    groups = list(groups)
    if not groups:
        raise ValueError("跨源检查需要至少一组已实证的冗余映射，不允许空组空跑。")
    bad: set = set()
    for group in groups:
        tol_g = tol if tol is not None else group.tol
        combined = np.stack(df[group.combined_col].to_numpy()).astype(float)
        rebuilt = _rebuild(df, group)
        m = np.abs(combined - rebuilt).max(axis=1)
        bad.update(np.where(m > tol_g)[0].tolist())
    return CheckResult(
        name="跨源一致", layer="跨源一致性",
        metric="组合向量与子特征副本不一致的帧数（任一组超容忍）",
        scope="全部轨迹全部帧 × " + "；".join(g.name for g in groups),
        threshold=f"max|组合-重建| <= {tol if tol is not None else groups[0].tol}",
        bad_rows=bad,
        note="跨源冗余使部分同步伪造可证伪；全副本一致伪造仍不可见，不说绝对防假。",
    )


def full_copy_sync_forgery(df: pd.DataFrame, groups, rate: float,
                           seed: int = C.DEFAULT_SEED) -> set:
    """D8+ 全副本同步伪造：同一物理量在全部副本按同一偏移一致改。

    用于实证跨源检查的覆盖度边界：全副本一致伪造应仍然 0 检出。
    伪造口径：对每个映射片段，子特征切片与组合向量对应切片加同一偏移
    （域内 +0.2 rad，与 D8 同口径）；未涉物理量（头/腰等）不动。
    只改内存副本，不落盘（与反路注入器同纪律）。
    """
    rng = np.random.default_rng(seed)
    rows = np.arange(len(df))
    k = max(1, int(len(rows) * rate))
    picked = np.sort(rng.choice(rows[1:], size=min(k, len(rows) - 1), replace=False))
    offset = 0.2  # 与 D8 同口径：域内 +0.2 rad
    touched: set = set()
    for group in groups:
        combined = np.stack(df[group.combined_col].to_numpy()).astype(float)
        for col, s, e, cstart in group.parts:
            mat = np.stack(df[col].to_numpy()).astype(float)
            mat[np.ix_(picked, np.arange(s, e))] += offset
            df[col] = pd.Series(list(mat), index=df.index)
            combined[np.ix_(picked, np.arange(cstart, cstart + (e - s)))] += offset
            touched.add(col)
        df[group.combined_col] = pd.Series(list(combined), index=df.index)
    # 正典列同步改（COL_STATE/COL_ACTION 与关节子列同源）；
    # 已被片段映射改过的列不重复加偏移（否则副本不一致，伪造自露破绽）。
    for col in (C.COL_STATE, C.COL_ACTION):
        if col in touched:
            continue
        mat = np.stack(df[col].to_numpy()).astype(float)
        mat[picked] += offset
        df[col] = pd.Series(list(mat), index=df.index)
    return set(picked.tolist())


def d8_narrowing_experiment(df: pd.DataFrame, groups, rates=None,
                            seed: int = C.DEFAULT_SEED,
                            action_semantics: str = "absolute-teleop") -> dict:
    """D8 边界收窄实验：部分同步伪造 vs 全副本同步伪造，双口径如实报。

    - D8（部分同步）：注入器只改 state/action 独立列，组合向量副本未同步
      → 跨源检查应收出（毛/净双口径）；
    - D8+（全副本同步）：全部冗余副本一致改 → 单源与跨源全部不可见
      （覆盖度边界实证，不说绝对防假）。
    """
    from .checkers import run_all
    from .injectors import inject

    rates = list(rates or C.DEFAULT_RATES)
    eps = _episode_slices(df, C.COL_TS, C.COL_EP)
    native_single = {n: set(r.bad_rows) for n, r in
                     run_all(df, eps, action_semantics=action_semantics).items()}
    native_cross = set(chk_cross_source(df, groups).bad_rows)
    native_union = set().union(*native_single.values()) | native_cross

    results = {}
    for rate in rates:
        # --- D8 部分同步（既有注入器口径） ---
        d, injected = inject(df.copy(), "D8同步伪造", rate, seed)
        single = {n: set(r.bad_rows) for n, r in
                  run_all(d, eps, action_semantics=action_semantics).items()}
        cross = set(chk_cross_source(d, groups).bad_rows)
        caught_single = set().union(*single.values()) if single else set()
        inter_s, inter_c = caught_single & injected, cross & injected
        net_c = inter_c - native_union
        results[f"D8部分同步_rate_{rate}"] = {
            "injected": len(injected),
            "single_source_caught": len(inter_s),
            "cross_source_caught": len(inter_c),
            "cross_source_detection_pct": round(len(inter_c) / len(injected) * 100, 2) if injected else None,
            "cross_source_net_pct": round(len(net_c) / len(injected) * 100, 2) if injected else None,
        }
        # --- D8+ 全副本同步（覆盖度边界） ---
        d2 = df.copy()
        injected_full = full_copy_sync_forgery(d2, groups, rate, seed)
        single2 = {n: set(r.bad_rows) for n, r in
                   run_all(d2, eps, action_semantics=action_semantics).items()}
        cross2 = set(chk_cross_source(d2, groups).bad_rows)
        caught2 = set().union(*single2.values()) | cross2
        inter_full = caught2 & injected_full
        net_full = inter_full - native_union
        results[f"D8全副本同步_rate_{rate}"] = {
            "injected": len(injected_full),
            "caught_any": len(inter_full),
            "detection_pct": round(len(inter_full) / len(injected_full) * 100, 2) if injected_full else None,
            "net_caught": len(net_full),
            "net_detection_pct": round(len(net_full) / len(injected_full) * 100, 2) if injected_full else None,
        }
    return {
        "baseline": {"单源命中帧数": {n: len(s) for n, s in native_single.items()},
                     "跨源命中帧数": len(native_cross)},
        "seed": seed,
        "rates": rates,
        "results": results,
        "note": "跨源冗余使部分同步伪造可证伪（组合向量副本未同步即被跨源检查命中）；"
                "全副本一致伪造仍不可见——覆盖度边界实证，不说绝对防假。",
    }
