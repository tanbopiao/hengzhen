# -*- coding: utf-8 -*-
"""v0.5.0 口径审计三件套单测：报告哈希、例外 schema、口径版本化。

对应评测线联动方案 4.1（报告 SHA256 可回溯）、4.2（例外进 schema）、
4.3（口径版本递增+快照哈希）。
"""
import json

import numpy as np
import pandas as pd
import pytest

from hengzhen import (CALIBER_VERSION, KNOWN_EXCEPTIONS,
                      caliber_snapshot, caliber_snapshot_sha256,
                      compute_report_sha256)
from hengzhen.checkers import run_all
from hengzhen.grading import grade
from hengzhen.report import build_report, save_report


@pytest.fixture
def clean_df():
    """30Hz、14 关节、两段轨迹的干净数据（与既有测试同构造口径）。"""
    rng = np.random.default_rng(20261208)
    rows = []
    for ep in range(2):
        for i in range(50):
            rows.append({
                "timestamp": i / 30.0,
                "episode_index": ep,
                "frame_index": i,
                "observation.state.joint.position": [float(rng.uniform(-0.5, 0.5)) for _ in range(14)],
                "action.joint.position": None,  # 稍后按语义填
                "skill": "pick",
                "action_text": "pick the block",
            })
    df = pd.DataFrame(rows)
    # absolute-teleop 同源口径：action 与 state 逐位相等
    df["action.joint.position"] = df["observation.state.joint.position"]
    return df


def test_report_sha256_present_and_verifiable(clean_df, tmp_path):
    """报告落盘后带 report_sha256，且可对正文重算核验。"""
    rep = build_report(clean_df, str(tmp_path))
    out = tmp_path / "r.json"
    sha = save_report(rep, str(out))
    assert sha and len(sha) == 64
    loaded = json.loads(out.read_text(encoding="utf-8"))
    assert loaded["report_sha256"] == sha
    # 重算：正文（去掉哈希字段）规范序列化后哈希一致
    body = {k: v for k, v in loaded.items() if k != "report_sha256"}
    assert compute_report_sha256(body) == sha
    # 正文任何改动都会改变哈希
    body_tampered = dict(body)
    body_tampered["tampered"] = True
    assert compute_report_sha256(body_tampered) != sha


def test_exceptions_in_schema(clean_df):
    """已知例外随 run_all 进 CheckResult，机器可读三字段齐全。"""
    results = run_all(clean_df, action_semantics="absolute-teleop")
    exc = results["动作一致"].exceptions
    assert exc == KNOWN_EXCEPTIONS["动作一致"]
    for item in exc:
        assert set(item) == {"适用条件", "豁免口径", "依据"}
    d = results["动作一致"].to_dict()
    assert d["exceptions"] == exc
    # 无例外的检查不携带该键
    assert "exceptions" not in results["时间戳单调"].to_dict()


def test_caliber_version_and_snapshot_hash(clean_df):
    """分级输出携带口径版本与快照哈希；快照哈希稳定可复算。"""
    results = run_all(clean_df, action_semantics="absolute-teleop")
    g = grade(results, len(clean_df))
    assert g["口径版本"] == CALIBER_VERSION
    assert g["口径快照哈希"] == caliber_snapshot_sha256()
    assert len(g["口径快照哈希"]) == 64
    snap = caliber_snapshot()
    assert snap["口径版本"] == CALIBER_VERSION
    assert snap["严重度权重"]["NaN"]["严重度"] == "critical"
    # 快照哈希对同一口径稳定
    assert caliber_snapshot_sha256() == caliber_snapshot_sha256()
