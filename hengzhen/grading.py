# -*- coding: utf-8 -*-
"""衡真分级刻度：四查五闸命中按严重度折算 A/B/C/D 数据可信度等级。

设计纪律（方向三，v0.3；与方法文短板定级同构）：
- 短板定级，不搞加权平均掩盖：任一 critical 检查命中（NaN/格式/时间戳单调）
  直接 D 级——一票降级，短板决定水位；
- 无 critical 时按加权缺陷密度分档：密度 = Σ(权重×命中帧数)/总帧数；
- 等级携带口径三元组可复算：权重、分档阈值、命中明细全部进报告；
- 刻度自成体系，只量数据可信度，不与智能体评级混用（方法文边界不变）。
"""
from __future__ import annotations

import hashlib
import json

# 检查名 -> (严重度, 权重)。严重度 critical 一票降级；权重用于缺陷密度。
SEVERITY = {
    "时间戳单调": ("critical", 4),
    "NaN": ("critical", 4),
    "格式": ("critical", 4),
    "节拍": ("major", 3),
    "数值域": ("major", 3),
    "动作一致": ("major", 3),
    "跨源一致": ("major", 3),
    "去重": ("minor", 2),
    "字段完备": ("minor", 1),
}

GRADE_BANDS = (("A", 0.0, "==0"), ("B", 0.01, "<1%"), ("C", 0.05, "<5%"), ("D", None, ">=5% 或任一 critical 命中"))

# ---- 口径版本与冻结（v0.5，评测线联动方案 4.3）----
# 口径任何变更须递增版本号并留存旧快照，禁止原地改写（只增不覆盖同纪律）。
# 变更记录：0.5.0 首次引入口径版本化；权重/阈值与 0.4.0 完全一致（无口径变化）。
CALIBER_VERSION = "hengzhen-caliber/0.5.0"
CALIBER_CHANGELOG = (
    "0.5.0: 引入口径版本化与快照哈希；权重、分档阈值与 0.4.0 一致，无口径变化。"
)


def caliber_snapshot() -> dict:
    """当前判分口径完整快照：权重、分档、一票降级规则，可独立复算。"""
    return {
        "口径版本": CALIBER_VERSION,
        "严重度权重": {k: {"严重度": v[0], "权重": v[1]} for k, v in SEVERITY.items()},
        "分档阈值": {b[0]: b[2] for b in GRADE_BANDS},
        "一票降级": "任一 critical（时间戳单调/NaN/格式）命中直接 D 级",
        "变更记录": CALIBER_CHANGELOG,
    }


def caliber_snapshot_sha256() -> str:
    """口径快照的 SHA256：任何口径改动都会改变此哈希，快照可审计。"""
    payload = json.dumps(caliber_snapshot(), ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def grade(results: dict, total_frames: int) -> dict:
    """按检查结果定级：返回等级、缺陷密度、短板清单（每项带口径三元组）。

    results: {检查名: CheckResult}（run_all 输出，可含跨源一致）。
    total_frames: 总帧数（密度分母）。
    """
    if total_frames <= 0:
        raise ValueError(f"总帧数须为正，收到 {total_frames}，无法定级。")
    shortfalls = []
    weighted = 0.0
    critical_hit = False
    for name, r in results.items():
        if name not in SEVERITY or r.hits == 0:
            continue
        severity, weight = SEVERITY[name]
        if severity == "critical":
            critical_hit = True
        weighted += weight * r.hits
        shortfalls.append({
            "检查": name, "严重度": severity, "命中帧数": r.hits,
            "命中率": round(r.hits / total_frames * 100, 3),
            "口径三元组": r.triplet(),
        })
    density = weighted / total_frames
    if critical_hit or density >= 0.05:
        letter = "D"
    elif density == 0:
        letter = "A"
    elif density < 0.01:
        letter = "B"
    else:
        letter = "C"
    return {
        "等级": letter,
        "缺陷密度": round(density, 6),
        "密度口径": "Σ(严重度权重×命中帧数)/总帧数；权重 " +
                    "；".join(f"{k}={v[1]}({v[0]})" for k, v in SEVERITY.items()),
        "一票降级": "任一 critical（时间戳单调/NaN/格式）命中直接 D 级，不搞加权平均",
        "分档阈值": "A=密度0；B<1%；C<5%；D>=5% 或 critical 命中",
        "总帧数": total_frames,
        "短板清单": shortfalls,
        "口径版本": CALIBER_VERSION,
        "口径快照哈希": caliber_snapshot_sha256(),
        "边界": "刻度只量数据可信度，不与智能体评级混用；"
                "密度是量化参考，critical 一票降级是裁决规则。",
    }
