# -*- coding: utf-8 -*-
"""衡真跨源一致性单测：映射核验、部分同步伪造可证伪、全副本边界。"""
from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from hengzhen import config as C
from hengzhen.cross_source import (AGIBOT_V3_STATE, CrossSourceGroup,
                                   chk_cross_source, d8_narrowing_experiment,
                                   full_copy_sync_forgery, verify_group)
from hengzhen.injectors import inject


def make_df_with_redundancy(n=100, n_joints=14):
    """合成带跨源冗余的数据：组合向量 = head2+jointL7+effL+jointR7+effR+waist2。"""
    rows = []
    for i in range(n):
        jp = np.full(n_joints, 0.1 + 0.01 * i)
        ep = np.array([0.2, 0.3])
        hp = np.array([0.05, 0.06])
        wp = np.array([0.01, 0.02])
        combined = np.concatenate([hp, jp[0:7], ep[0:1], jp[7:14], ep[1:2], wp])
        rows.append({
            C.COL_TS: i / 30.0, C.COL_EP: 0, C.COL_FRAME: i,
            C.COL_STATE: jp, C.COL_ACTION: jp.copy(),
            "skill": "pick", "action_text": "pick",
            "observation.state": combined,
            "observation.state.joint.position": jp,
            "observation.state.effector.position": ep,
            "observation.state.head.position": hp,
            "observation.state.waist.position": wp,
        })
    df = pd.DataFrame(rows)
    for col in (C.COL_STATE, C.COL_ACTION, "observation.state",
                "observation.state.joint.position",
                "observation.state.effector.position",
                "observation.state.head.position",
                "observation.state.waist.position"):
        df[col] = df[col].apply(np.asarray)
    return df


GROUP = CrossSourceGroup(
    name="合成冗余组", combined_col="observation.state",
    parts=(
        ("observation.state.head.position", 0, 2, 0),
        ("observation.state.joint.position", 0, 7, 2),
        ("observation.state.effector.position", 0, 1, 9),
        ("observation.state.joint.position", 7, 14, 10),
        ("observation.state.effector.position", 1, 2, 17),
        ("observation.state.waist.position", 0, 2, 18),
    ),
)


class TestCrossSource(unittest.TestCase):
    def setUp(self):
        self.df = make_df_with_redundancy()

    def test_verify_group_zero_error(self):
        self.assertEqual(verify_group(self.df, GROUP), 0.0)

    def test_clean_cross_check_zero_hits(self):
        r = chk_cross_source(self.df, [GROUP])
        self.assertEqual(r.hits, 0)

    def test_empty_groups_rejected(self):
        with self.assertRaises(ValueError):
            chk_cross_source(self.df, [])

    def test_partial_sync_forgery_caught(self):
        """部分同步伪造：只改独立列，组合向量未同步 → 跨源命中。"""
        d, injected = inject(self.df.copy(), "D8同步伪造", 0.2, seed=20261206)
        r = chk_cross_source(d, [GROUP])
        caught = r.bad_rows & injected
        self.assertGreater(len(caught), 0, "部分同步伪造应被跨源检查命中")
        self.assertEqual(len(caught), len(injected), "D8 只改独立列，应全部被跨源命中")

    def test_full_copy_forgery_invisible(self):
        """全副本同步伪造：跨源同样不可见（覆盖度边界实证）。"""
        d = self.df.copy()
        injected = full_copy_sync_forgery(d, [GROUP], 0.2, seed=20261206)
        r = chk_cross_source(d, [GROUP])
        self.assertEqual(len(r.bad_rows & injected), 0,
                         "全副本一致伪造应不可见（设计边界）")

    def test_d8_narrowing_experiment_shape(self):
        out = d8_narrowing_experiment(self.df, [GROUP], rates=(0.1,))
        self.assertIn("D8部分同步_rate_0.1", out["results"])
        self.assertIn("D8全副本同步_rate_0.1", out["results"])
        part = out["results"]["D8部分同步_rate_0.1"]
        self.assertEqual(part["cross_source_detection_pct"], 100.0)
        full = out["results"]["D8全副本同步_rate_0.1"]
        self.assertEqual(full["detection_pct"], 0.0)


if __name__ == "__main__":
    unittest.main()
