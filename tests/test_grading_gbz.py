# -*- coding: utf-8 -*-
"""衡真分级刻度与国标检查组单测。"""
from __future__ import annotations

import shutil
import tempfile
import unittest

import numpy as np

from hengzhen import config as C
from hengzhen.checkers import run_all
from hengzhen.gbz import GBZ_CLAUSES, run_gbz
from hengzhen.grading import grade


def make_df(n_eps=1, n_frames=50):
    meta, states = [], []
    for ep in range(n_eps):
        for f in range(n_frames):
            q = np.full(C.N_JOINTS, 0.1 + 0.01 * f)
            meta.append({C.COL_TS: 1000.0 + ep * 100.0 + f / 30.0,
                         C.COL_EP: ep, C.COL_FRAME: f,
                         "skill": "pick", "action_text": "pick the block"})
            states.append(q.copy())
    import pandas as pd
    df = pd.DataFrame(meta)
    df[C.COL_STATE] = pd.Series(states, dtype=object)
    df[C.COL_ACTION] = df[C.COL_STATE]
    return df


class TestGrading(unittest.TestCase):
    def test_clean_is_a(self):
        df = make_df()
        g = grade(run_all(df), len(df))
        self.assertEqual(g["等级"], "A")
        self.assertEqual(g["缺陷密度"], 0)
        self.assertEqual(g["短板清单"], [])

    def test_critical_hit_downgrades_to_d(self):
        df = make_df()
        df.at[10, C.COL_STATE] = np.full(C.N_JOINTS, np.nan)  # NaN = critical
        g = grade(run_all(df), len(df))
        self.assertEqual(g["等级"], "D")
        self.assertTrue(any(s["严重度"] == "critical" for s in g["短板清单"]))

    def test_minor_hits_band(self):
        df = make_df(n_frames=200)
        # 字段完备 minor 权重1：命中 1 帧 → 密度 1/200=0.005 → B；命中 2 帧 → 0.01 → C
        df.at[5, "skill"] = ""
        g = grade(run_all(df), len(df))
        self.assertEqual(g["等级"], "B")
        df.at[6, "skill"] = ""
        g2 = grade(run_all(df), len(df))
        self.assertEqual(g2["等级"], "C")  # 2/200 = 0.01 → C

    def test_zero_frames_rejected(self):
        with self.assertRaises(ValueError):
            grade({}, 0)

    def test_shortfall_carries_triplet(self):
        df = make_df()
        df.at[5, "skill"] = ""
        g = grade(run_all(df), len(df))
        for s in g["短板清单"]:
            t = s["口径三元组"]
            self.assertTrue(t["指标"] and t["范围"] and t["阈值"])


class TestGbz(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        make_df().to_parquet(f"{self.tmp}/a.parquet")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_clauses_covered(self):
        self.assertGreaterEqual(len(GBZ_CLAUSES), 10)
        types = {c["type"] for c in GBZ_CLAUSES}
        self.assertEqual(types, {"实跑", "留底", "机制"})

    def test_run_gbz_shape(self):
        out = run_gbz(make_df(), self.tmp)
        self.assertEqual(len(out["clauses"]), len(GBZ_CLAUSES))
        self.assertTrue(out["出生留底"]["dataset_sha256"])
        for c in out["clauses"]:
            if c["类型"] == "实跑":
                self.assertIn(c["判定"], ("PASS", "HIT"))
                self.assertIn("命中帧数", c)
        self.assertGreaterEqual(len(out["标准外增量"]), 4)

    def test_run_gbz_clean_all_pass(self):
        out = run_gbz(make_df(), self.tmp)
        for c in out["clauses"]:
            if c["类型"] == "实跑":
                self.assertEqual(c["判定"], "PASS", f"{c['条款']} 应零命中")


if __name__ == "__main__":
    unittest.main()
