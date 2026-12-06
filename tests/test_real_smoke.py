# -*- coding: utf-8 -*-
"""衡真真实数据冒烟测试：AgiBot World Alpha 正路基线复现 11-29 留档口径。

正路基线（2026-11-29 留档）：去重 202、字段完备 50,117、其余 0。
设置环境变量 HENGZHEN_REAL_DATA 指向 agibot_sample 目录后运行；
未设置时跳过。
"""
from __future__ import annotations

import os
import unittest

from hengzhen.adapters import load_auto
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

    def test_adapter_equivalent_to_canonical(self):
        """v0.2 适配器自动识别后与正典加载器逐项等价（同目录同口径）。"""
        df_a, meta = load_auto(REAL_DATA)
        self.assertEqual(meta.adapter, "LeRobot")
        df_c = load_parquet_dir(REAL_DATA)
        self.assertEqual(len(df_a), len(df_c))
        ga = {n: r.hits for n, r in run_all(df_a).items()}
        gc = {n: r.hits for n, r in run_all(df_c).items()}
        self.assertEqual(ga, gc)

    def test_cross_groups_declared_and_clean(self):
        """v0.3 跨源映射抽样实证通过并声明，正路跨源检查零命中。"""
        from hengzhen.cross_source import CrossSourceGroup, chk_cross_source
        df_a, meta = load_auto(REAL_DATA)
        self.assertEqual(len(meta.cross_groups), 2, "AgiBot v3.0 应声明状态+动作两组映射")
        groups = [CrossSourceGroup.from_dict(g) for g in meta.cross_groups]
        r = chk_cross_source(df_a, groups)
        self.assertEqual(r.hits, 0, "正路跨源检查应零命中")


if __name__ == "__main__":
    unittest.main()
