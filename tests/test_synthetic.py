# -*- coding: utf-8 -*-
"""衡真合成数据单测：四查五闸 + 反路注入 D1–D8。"""
from __future__ import annotations

import shutil
import tempfile
import unittest

import numpy as np
import pandas as pd

from hengzhen import config as C
from hengzhen.checkers import _episode_slices, chk_dup, chk_track, run_all
from hengzhen.evaluate import evaluate_defect
from hengzhen.injectors import INJECTORS, inject
from hengzhen.loaders import fingerprint


def make_df(n_eps=2, n_frames=100, n_joints=C.N_JOINTS, rate=C.EXPECTED_RATE_HZ):
    meta, states, actions = [], [], []
    for ep in range(n_eps):
        t0 = 1000.0 + ep * 100.0
        for f in range(n_frames):
            q = np.full(n_joints, 0.1 + 0.01 * f)
            meta.append({
                C.COL_TS: t0 + f / rate,
                C.COL_EP: ep,
                C.COL_FRAME: f,
                "skill": "pick",
                "action_text": "pick the block",
            })
            states.append(q.copy())
            actions.append(q.copy())
    df = pd.DataFrame(meta)
    # 显式保持 object 列，避免 pandas 把等长数组折叠成二维列
    df[C.COL_STATE] = pd.Series(states, dtype=object)
    df[C.COL_ACTION] = pd.Series(actions, dtype=object)
    return df


class TestClean(unittest.TestCase):
    def test_clean_all_zero(self):
        df = make_df()
        results = run_all(df)
        for name, r in results.items():
            self.assertEqual(r.hits, 0, f"{name} 应零命中")

    def test_triplet_present(self):
        df = make_df()
        for r in run_all(df).values():
            t = r.triplet()
            self.assertTrue(t["指标"] and t["范围"] and t["阈值"])

    def test_track_requires_semantics(self):
        df = make_df()
        with self.assertRaises(ValueError):
            chk_track(df)
        with self.assertRaises(ValueError):
            chk_track(df, action_semantics="incremental")  # 未声明积分口径，拒绝

    def test_incremental_delta_semantics(self):
        """增量动作积分口径：state[t]+action[t]=state[t+1]，有效检查。"""
        df = make_df(n_eps=1, n_frames=10)
        # 构造一致增量：action[t] = state[t+1] - state[t]
        for i in range(9):
            df.at[i + 1, C.COL_STATE] = df.at[i, C.COL_STATE] + 0.01
            df.at[i, C.COL_ACTION] = np.full(C.N_JOINTS, 0.01)
        df.at[9, C.COL_ACTION] = np.full(C.N_JOINTS, 0.01)  # 末帧无后继
        eps = _episode_slices(df, C.COL_TS, C.COL_EP)
        r = chk_track(df, eps, action_semantics="incremental-delta")
        self.assertEqual(r.hits, 0)
        # 篡改一帧增量 → 命中
        df.at[3, C.COL_ACTION] = np.full(C.N_JOINTS, 0.5)
        r2 = chk_track(df, eps, action_semantics="incremental-delta")
        self.assertIn(4, r2.bad_rows)

    def test_dedup_catches_copy(self):
        df = make_df()
        df.at[5, C.COL_STATE] = df.at[4, C.COL_STATE]
        eps = _episode_slices(df, C.COL_TS, C.COL_EP)
        self.assertIn(5, chk_dup(df, eps).bad_rows)


class TestReversePath(unittest.TestCase):
    def test_d1_to_d7_fully_caught(self):
        df = make_df()
        for d in [k for k in INJECTORS if not k.startswith("D8")]:
            out = evaluate_defect(df, d, 1.0)
            self.assertEqual(out["detection_pct"], 100.0, f"{d} 应全拦")
            first = out["caught_by_expected"]
            self.assertGreater(first, 0, f"{d} 应由第一责任检查命中")

    def test_d8_boundary_zero_detection(self):
        df = make_df()
        out = evaluate_defect(df, "D8同步伪造", 1.0)
        self.assertEqual(out["injected"], len(df))
        self.assertEqual(out["detection_pct"], 0.0, "同步伪造属设计边界，应 0 检出")

    def test_inject_no_mutation(self):
        df = make_df()
        before = df[C.COL_STATE][3].copy()
        inject(df, "D3关节越界", 0.5)
        np.testing.assert_array_equal(df[C.COL_STATE][3], before)


class TestFingerprint(unittest.TestCase):
    def test_deterministic_and_sensitive(self):
        tmp = tempfile.mkdtemp()
        try:
            df = make_df(n_eps=1, n_frames=10)
            df.to_parquet(f"{tmp}/a.parquet")
            f1 = fingerprint(tmp)
            f1b = fingerprint(tmp)
            self.assertEqual(f1["dataset_sha256"], f1b["dataset_sha256"])
            df.to_parquet(f"{tmp}/b.parquet")
            f2 = fingerprint(tmp)
            self.assertNotEqual(f1["dataset_sha256"], f2["dataset_sha256"])
            self.assertEqual(f2["frames"], 20)
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
