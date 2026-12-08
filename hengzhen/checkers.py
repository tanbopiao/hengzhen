# -*- coding: utf-8 -*-
"""衡真检查器：物理一致性四查 + 五道闸。

设计纪律（来自方法文《具身智能数据可信度评估方法》四层机制）：
- 每个检查返回 CheckResult，携带口径三元组（指标/范围/阈值），可复算；
- 动作-状态一致性检查必须显式声明动作语义，否则拒绝执行——
  对同源录制字段做一致性检查是恒真式（action==state 逐位相等），
  不是有效检查。教训来自 2026-11-29 实跑：未声明语义的 track 检查
  对真实数据只会得到 0 误差的假安心。
- 物理检查只保文件内部质量；真实性基于对来源的信任（源头锚），
  同步伪造（D8）是设计边界，不说绝对防假。
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import config as C


@dataclass
class CheckResult:
    """单项检查结果。bad_rows 为命中行号集合（对齐 df 的 RangeIndex）。

    v0.5 起携带 exceptions：结构化例外清单（机器可读，不靠文档披露）。
    每条例外为 {"适用条件", "豁免口径", "依据"} 三字段——例外进 schema，
    文档只作人读投影（HandsOn 教训的制度化，见评测线联动方案 4.2）。
    """

    name: str
    layer: str            # "物理一致性四查" | "五道闸"
    metric: str           # 口径三元组：指标
    scope: str            # 口径三元组：范围
    threshold: str        # 口径三元组：阈值
    bad_rows: set = field(default_factory=set)
    note: str = ""
    exceptions: list = field(default_factory=list)

    @property
    def hits(self) -> int:
        return len(self.bad_rows)

    def triplet(self) -> dict:
        return {"指标": self.metric, "范围": self.scope, "阈值": self.threshold}

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "layer": self.layer,
            "hits": self.hits,
            "口径三元组": self.triplet(),
            **({"note": self.note} if self.note else {}),
            **({"exceptions": self.exceptions} if self.exceptions else {}),
        }


# 已知例外注册表：检查名 -> 例外清单。例外进 schema，随报告留档可审计。
KNOWN_EXCEPTIONS = {
    "动作一致": [{
        "适用条件": "action 与 state 同源同改（D8 同步伪造）",
        "豁免口径": "本检查对该类篡改不可见，不计入拦截",
        "依据": "设计边界 D8；跨源冗余可部分收窄（cross_source 模块）",
    }],
}


def _episode_slices(df: pd.DataFrame, ts: str, ep: str):
    """每个 episode 内按 frame_index 排好的行号数组。"""
    return [
        (e, g.sort_values(C.COL_FRAME).index.to_numpy())
        for e, g in df.groupby(ep)
    ]


# ---------------- 物理一致性四查 ----------------

def chk_nonmono(df: pd.DataFrame, eps=None, **_) -> CheckResult:
    """查1 时间戳单调：episode 内时间戳必须严格递增。"""
    eps = eps or _episode_slices(df, C.COL_TS, C.COL_EP)
    bad: set = set()
    for _, rows in eps:
        t = df.loc[rows, C.COL_TS].to_numpy()
        d = np.diff(t)
        bad.update(rows[1:][d <= 0].tolist())
    return CheckResult(
        name="时间戳单调", layer="物理一致性四查",
        metric="episode 内相邻帧时间差 <= 0 的帧数",
        scope="全部轨迹全部帧（按 frame_index 排序后）",
        threshold="严格递增（diff > 0）",
        bad_rows=bad,
    )


def chk_jitter(df: pd.DataFrame, eps=None, rate_hz: float = C.EXPECTED_RATE_HZ,
               tol_s: float = C.JITTER_TOL_S, **_) -> CheckResult:
    """查2 节拍：相邻帧时间差偏离期望节拍超过容忍即命中。"""
    eps = eps or _episode_slices(df, C.COL_TS, C.COL_EP)
    bad: set = set()
    for _, rows in eps:
        t = df.loc[rows, C.COL_TS].to_numpy()
        d = np.diff(t)
        bad.update(rows[1:][np.abs(d - 1.0 / rate_hz) > tol_s].tolist())
    return CheckResult(
        name="节拍", layer="物理一致性四查",
        metric="相邻帧时间差偏离 1/rate 的帧数",
        scope="全部轨迹全部帧",
        threshold=f"|diff - {1.0/rate_hz:.6f}s| <= {tol_s}s（±{tol_s*1000:.0f}ms）",
        bad_rows=bad,
    )


def _state_matrix(df: pd.DataFrame) -> np.ndarray:
    return np.stack(df[C.COL_STATE].to_numpy()).astype(float)


def chk_range(df: pd.DataFrame, limit_rad: float = C.RANGE_LIMIT_RAD, **_) -> CheckResult:
    """查3 数值域：任一关节 |q| 超限即命中。"""
    arr = _state_matrix(df)
    bad = set(np.where((np.abs(arr) > limit_rad).any(axis=1))[0].tolist())
    return CheckResult(
        name="数值域", layer="物理一致性四查",
        metric="任一关节 |q| 超限的帧数",
        scope="全部轨迹全部帧的关节状态向量",
        threshold=f"|q| <= {limit_rad:.4f} rad",
        bad_rows=bad,
    )


def chk_nan(df: pd.DataFrame, **_) -> CheckResult:
    """查4 NaN/缺失：关节状态含 NaN 即命中。"""
    arr = _state_matrix(df)
    bad = set(np.where(np.isnan(arr).any(axis=1))[0].tolist())
    return CheckResult(
        name="NaN", layer="物理一致性四查",
        metric="关节状态含 NaN 的帧数",
        scope="全部轨迹全部帧",
        threshold="无 NaN",
        bad_rows=bad,
    )


# ---------------- 五道闸 ----------------

def chk_format(df: pd.DataFrame, n_joints: int = C.N_JOINTS, **_) -> CheckResult:
    """闸1 格式：状态/动作可解析且维度正确。"""
    bad: set = set()
    for col in (C.COL_STATE, C.COL_ACTION):
        lens = np.fromiter((len(v) for v in df[col]), dtype=int, count=len(df))
        bad.update(np.where(lens != n_joints)[0].tolist())
    return CheckResult(
        name="格式", layer="五道闸",
        metric="状态/动作向量不可解析或维度错误的帧数",
        scope="全部轨迹全部帧",
        threshold=f"一维、长度 {n_joints}",
        bad_rows=bad,
    )


def chk_field(df: pd.DataFrame, eps=None, text_fields=None, **_) -> CheckResult:
    """闸2 字段完备：任一标注字段缺失/空串即命中（并集口径）。"""
    text_fields = text_fields or C.TEXT_FIELDS
    m = pd.Series(False, index=df.index)
    for f in text_fields:
        m |= df[f].isna() | (df[f] == "")
    bad = set(np.where(m.to_numpy())[0].tolist())
    return CheckResult(
        name="字段完备", layer="五道闸",
        metric="标注字段缺失或空串的帧数（并集）",
        scope="全部轨迹全部帧 × " + "/".join(text_fields),
        threshold="字段非空",
        bad_rows=bad,
    )


def chk_dup(df: pd.DataFrame, eps=None, **_) -> CheckResult:
    """闸4 去重：episode 内相邻帧状态向量完全相等即命中。"""
    eps = eps or _episode_slices(df, C.COL_TS, C.COL_EP)
    bad: set = set()
    for _, rows in eps:
        a = _state_matrix(df.loc[rows])
        same = np.all(np.diff(a, axis=0) == 0, axis=1)
        bad.update(rows[1:][same].tolist())
    return CheckResult(
        name="去重", layer="五道闸",
        metric="与前一帧状态向量逐位全等的帧数",
        scope="全部轨迹全部帧（episode 内相邻比较）",
        threshold="相邻帧状态不得逐位全等",
        bad_rows=bad,
    )


def chk_track(df: pd.DataFrame, eps=None, action_semantics: str | None = None,
              tol_rad: float = C.TRACK_TOL_RAD, **_) -> CheckResult:
    """闸5 动作一致：按声明的动作语义核对动作-状态关系。

    恒真式教训（2026-11-29 实跑留档）：本数据集 action.joint.position 为
    绝对关节位置（遥操作录制），且与 observation.state.joint.position 逐位
    相等（同源字段）。对同源录制字段做一致性检查是恒真式，不是有效检查。
    因此本检查强制要求调用方显式声明动作语义：
      - "absolute-teleop"：绝对位置遥操作录制，与状态同源——检查有效但
        对同源字段预期 0 误差，命中即异常（或语义声明错误）；
      - "incremental-delta"：增量动作（逐帧关节增量），积分口径为
        「state[t] + action[t] = state[t+1]」——积分后与下一帧状态比对，
        动作与状态不同源，是有效检查；每条轨迹末帧无后继，不计入命中
        （如实标注覆盖度）；
      - "incremental"：未声明具体积分口径，拒绝执行（防恒真式假安心）；
      - 其他/未声明：拒绝执行。
    同步伪造（action 与 state 一起改）对本检查不可见，属设计边界（见 D8）；
    跨源冗余可部分收窄该边界（见 cross_source 模块，覆盖度如实标注）。
    """
    if action_semantics is None:
        raise ValueError(
            "动作语义未声明：请显式传入 action_semantics（如 'absolute-teleop' 或 "
            "'incremental-delta'）。对同源录制字段做一致性检查而不声明语义是恒真式，"
            "不是有效检查。"
        )
    if action_semantics == "incremental":
        raise ValueError(
            "动作语义 'incremental' 未声明具体积分口径，拒绝执行；"
            "请使用 'incremental-delta'（口径：state[t] + action[t] = state[t+1]）"
            "或其他显式声明的积分口径。"
        )
    eps = eps or _episode_slices(df, C.COL_TS, C.COL_EP)
    bad: set = set()
    if action_semantics == "incremental-delta":
        for _, rows in eps:
            s = _state_matrix(df.loc[rows])
            a = np.stack(df.loc[rows, C.COL_ACTION].to_numpy()).astype(float)
            if len(rows) < 2:
                continue
            predicted = s[:-1] + a[:-1]          # 积分：state[t] + action[t]
            actual = s[1:]                        # 下一帧状态
            m = np.abs(predicted - actual).max(axis=1)
            bad.update(rows[1:][m > tol_rad].tolist())
        return CheckResult(
            name="动作一致", layer="五道闸",
            metric="|state[t]+action[t] - state[t+1]| 最大关节偏差超容忍的帧数",
            scope="全部轨迹帧对（每轨迹末帧无后继，不计入）",
            threshold=f"max|s[t]+a[t]-s[t+1]| <= {tol_rad} rad（动作语义：{action_semantics}）",
            bad_rows=bad,
            note="增量动作积分口径已显式声明；同步伪造不可见属设计边界，跨源冗余可部分收窄。",
        )
    for _, rows in eps:
        s = _state_matrix(df.loc[rows])
        a = np.stack(df.loc[rows, C.COL_ACTION].to_numpy()).astype(float)
        m = np.abs(a - s).max(axis=1)
        bad.update(rows[m > tol_rad].tolist())
    return CheckResult(
        name="动作一致", layer="五道闸",
        metric="|action - state| 最大关节偏差超容忍的帧数",
        scope="全部轨迹全部帧（逐帧逐关节取最大）",
        threshold=f"max|a-s| <= {tol_rad} rad（动作语义：{action_semantics}）",
        bad_rows=bad,
        note="同步伪造（action 与 state 同改）不可见，属设计边界；防伪靠源头锚。",
    )


FOUR_CHECKS = (chk_nonmono, chk_jitter, chk_range, chk_nan)
FIVE_GATES = (chk_format, chk_field, chk_range, chk_dup, chk_track)


def run_all(df: pd.DataFrame, eps=None, action_semantics: str = "absolute-teleop",
            **kw) -> dict:
    """跑全部四查+五闸，返回 {检查名: CheckResult}。

    action_semantics 语义声明：库调用方换数据集前必须重新核实动作语义
    （本默认值仅对应已核实的 AgiBot 遥操作录制口径：action 与 state
    同源逐位相等）。未核实的语义声明等于没有声明——恒真式假安心由此生。
    """
    eps = eps or _episode_slices(df, C.COL_TS, C.COL_EP)
    out = {}
    for fn in FOUR_CHECKS:
        r = fn(df, eps=eps, **kw)
        out[r.name] = r
    for fn in FIVE_GATES:
        if fn is chk_range:      # 数值范围闸与查3同口径，避免重复计算
            continue
        if fn is chk_track:
            r = fn(df, eps=eps, action_semantics=action_semantics)
        else:
            r = fn(df, eps=eps)
        out[r.name] = r
    # v0.5：已知例外进 schema——注册表中的例外随 CheckResult 留档，机器可读。
    for name, exc in KNOWN_EXCEPTIONS.items():
        if name in out and not out[name].exceptions:
            out[name].exceptions = list(exc)
    return out
