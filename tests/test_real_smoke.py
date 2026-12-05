# -*- coding: utf-8 -*-
"""衡真真实数据冒烟测试：AgiBot World Alpha 正路基线复现 11-29 留档口径。

正路基线（2026-11-29 留档）：去重 202、字段完备 50,117、其余 0。
设置环境变量 HENGZHEN_REAL_DATA 指向 agibot_sample 目录后运行；
未设置时跳过。
"""
from __future__ import annotations

import os
import unittest

from hengzhen.checkers import run_all
from hengzhen.loaders import load_parquet_dir

REAL_DATA = os.environ.get("HENGZHEN_REAL_DATA")

EXPECTED_BASELINE = {
    "时间戳单调": 0, "节拍": 0, "数值域": 0, "NaN": 0,
    "格式": 0, "字段完备": 50117, "去重": 202, "动作一致": 0,
}


@unittest.skipUnless(REAL_DATA and os.path.isdir(REAL_DATA),
                     "需要 HENGZHEN_REAL_DATA 指向 agibot_sample 数据目录")
class TestRealBaseline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = load_parquet_dir(REAL_DATA)

    def test_frames(self):
        self.assertEqual(len(self.df), 388683)

    def test_baseline_matches_archive(self):
        results = run_all(self.df)
        got = {n: r.hits for n, r in results.items()}
        self.assertEqual(got, EXPECTED_BASELINE)


if __name__ == "__main__":
    unittest.main()
