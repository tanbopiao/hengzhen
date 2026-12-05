# -*- coding: utf-8 -*-
"""衡真（hengzhen）——具身智能数据验真模块：全局配置与口径常量。

所有阈值集中在此，任何检查结果都携带口径三元组（指标/范围/阈值），
保证「机制本身要被验」：同一份数据、同一套阈值，任何人可复算。
"""
from __future__ import annotations

import math

# ---- 列名（默认对齐 cadene/agibot_alpha_v30 schema，可按数据集覆盖） ----
COL_TS = "timestamp"                          # 时间戳（秒）
COL_EP = "episode_index"                      # 轨迹编号
COL_FRAME = "frame_index"                     # 帧序号
COL_STATE = "observation.state.joint.position"  # 关节状态（绝对位置，rad）
COL_ACTION = "action.joint.position"          # 关节动作（绝对位置，rad）
TEXT_FIELDS = ("skill", "action_text")        # 任务标注字段

# ---- 物理一致性四查阈值 ----
EXPECTED_RATE_HZ = 30.0     # 期望节拍
JITTER_TOL_S = 0.005        # 节拍偏差容忍 ±5ms
RANGE_LIMIT_RAD = math.pi   # 关节数值域 |q| <= pi（G1 关节限位粗检）

# ---- 五道闸阈值 ----
N_JOINTS = 14               # 关节维度（格式闸）
TRACK_TOL_RAD = 1e-3        # 动作-状态一致性容忍（rad）

# ---- 反路实验默认参数（与 2026-12-06 实验留档一致） ----
DEFAULT_SEED = 20261206
DEFAULT_RATES = (0.05, 0.10, 0.20)
