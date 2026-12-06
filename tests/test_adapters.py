# -*- coding: utf-8 -*-
"""衡真适配器单测：LeRobot v2/v3 合成目录 + 占位适配器边界。"""
from __future__ import annotations

import json
import shutil
import tempfile
import unittest

import numpy as np
import pandas as pd

from hengzhen import config as C
from hengzhen.adapters import (ADAPTERS, LeRobotAdapter, RLDSAdapter,
                               RoboMindAdapter, detect_format, load_auto)
from hengzhen.checkers import run_all


def _make_lerobot_dir(root: str, *, version: str = "v3.0",
                      state_col: str = "observation.state.joint.position",
                      action_col: str = "action.joint.position",
                      chunked: bool = True,
                      with_text_cols: bool = True,
                      n_eps: int = 2, n_frames: int = 50,
                      fps: float = 30.0) -> str:
    """合成一个 LeRobot 风格数据目录。"""
    import os
    os.makedirs(root, exist_ok=True)
    features = {
        state_col: {"dtype": "float32", "shape": [14]},
        action_col: {"dtype": "float32", "shape": [14]},
        "timestamp": {"dtype": "float32", "shape": [1]},
        "frame_index": {"dtype": "int64", "shape": [1]},
        "episode_index": {"dtype": "int64", "shape": [1]},
    }
    if with_text_cols:
        features["skill"] = {"dtype": "string", "shape": [1]}
        features["action_text"] = {"dtype": "string", "shape": [1]}
    if chunked:
        data_path = "data/chunk-{chunk_index:03d}/file-{file_index:03d}.parquet"
    else:
        data_path = "file-{file_index:03d}.parquet"
    info = {"codebase_version": version, "fps": fps, "features": features,
            "data_path": data_path, "total_episodes": n_eps}
    info_name = "info_v30.json" if version == "v3.0" else "info.json"
    with open(f"{root}/{info_name}", "w", encoding="utf-8") as f:
        json.dump(info, f)

    episodes = []
    for ep in range(n_eps):
        episodes.append({"episode_index": ep, "length": n_frames,
                         "tasks": [f"task {ep}: pick the block"]})
        rows, states, actions = [], [], []
        for fr in range(n_frames):
            q = np.full(14, 0.1 + 0.01 * fr)
            row = {
                "timestamp": fr / fps,
                "episode_index": ep,
                "frame_index": fr,
                state_col: q,
                action_col: q,
            }
            if with_text_cols:
                row["skill"] = f"skill-{ep}"
                row["action_text"] = f"task {ep}: pick the block"
            rows.append(row)
            states.append(q)
            actions.append(q)
        df = pd.DataFrame(rows)
        if chunked:
            import os
            os.makedirs(f"{root}/data/chunk-{ep:03d}", exist_ok=True)
            df.to_parquet(f"{root}/data/chunk-{ep:03d}/file-{ep:03d}.parquet")
        else:
            df.to_parquet(f"{root}/file-{ep:03d}.parquet")
    with open(f"{root}/episodes.jsonl", "w", encoding="utf-8") as f:
        for e in episodes:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    return root


class TestLeRobotDetect(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_detect_v3(self):
        d = _make_lerobot_dir(f"{self.tmp}/v3", version="v3.0")
        a = detect_format(d)
        self.assertIsInstance(a, LeRobotAdapter)

    def test_detect_v2(self):
        d = _make_lerobot_dir(f"{self.tmp}/v2", version="v2.0")
        a = detect_format(d)
        self.assertIsInstance(a, LeRobotAdapter)

    def test_detect_flat_parquet_falls_back(self):
        d = _make_lerobot_dir(f"{self.tmp}/flat", chunked=False)
        # 有 info.json 仍走 LeRobot 适配器（模板落空时递归兜底）
        a = detect_format(d)
        self.assertIsInstance(a, LeRobotAdapter)

    def test_detect_plain_dir_none(self):
        import os
        os.makedirs(f"{self.tmp}/plain", exist_ok=True)
        pd.DataFrame({"x": [1]}).to_parquet(f"{self.tmp}/plain/a.parquet")
        self.assertIsNone(detect_format(f"{self.tmp}/plain"))


class TestLeRobotLoad(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_load_v3_chunked_and_check_clean(self):
        d = _make_lerobot_dir(f"{self.tmp}/v3", version="v3.0")
        df, meta = load_auto(d)
        self.assertEqual(meta.adapter, "LeRobot")
        self.assertEqual(meta.codebase_version, "v3.0")
        self.assertEqual(meta.fps, 30.0)
        self.assertEqual(meta.n_joints, 14)
        self.assertEqual(meta.files, 2)
        self.assertEqual(len(df), 100)
        self.assertEqual(meta.state_col, "observation.state.joint.position")
        results = run_all(df)
        for name, r in results.items():
            self.assertEqual(r.hits, 0, f"{name} 应零命中")

    def test_load_v3_current_value_fallback(self):
        """v3.0 变体只有 current_value 特征列时按候选回退。"""
        d = _make_lerobot_dir(f"{self.tmp}/cv", version="v3.0",
                              state_col="observation.state.joint.current_value",
                              action_col="action.joint.current_value")
        df, meta = load_auto(d)
        self.assertEqual(meta.state_col, "observation.state.joint.current_value")
        self.assertEqual(meta.action_col, "action.joint.current_value")
        self.assertEqual(len(df), 100)

    def test_load_v2_text_fill_from_episodes(self):
        """parquet 无文本列时从 episodes 清单回填并留底。"""
        d = _make_lerobot_dir(f"{self.tmp}/v2", version="v2.0", with_text_cols=False)
        df, meta = load_auto(d)
        self.assertIn("episodes清单", meta.task_source)
        self.assertTrue((df["skill"] != "").all())
        self.assertTrue((df["action_text"] != "").all())
        results = run_all(df)
        self.assertEqual(results["字段完备"].hits, 0)

    def test_load_with_text_cols_keeps_parquet_source(self):
        """parquet 自带文本列时如实保留，不回填。"""
        d = _make_lerobot_dir(f"{self.tmp}/wt", with_text_cols=True)
        df, meta = load_auto(d)
        self.assertEqual(meta.task_source, "skill,action_text")
        self.assertTrue((df["skill"] == "skill-0").sum() == 50)

    def test_missing_required_column_rejected(self):
        """缺 timestamp 等必需列时显式拒绝，不猜。"""
        d = _make_lerobot_dir(f"{self.tmp}/bad")
        import glob as g
        p = g.glob(f"{d}/data/chunk-000/*.parquet")[0]
        df = pd.read_parquet(p).drop(columns=["timestamp"])
        df.to_parquet(p)
        with self.assertRaises(ValueError):
            load_auto(d)


class TestPlaceholders(unittest.TestCase):
    def test_placeholders_never_detect(self):
        self.assertFalse(RLDSAdapter().detect("/tmp"))
        self.assertFalse(RoboMindAdapter().detect("/tmp"))
        with self.assertRaises(NotImplementedError):
            RLDSAdapter().load("/tmp")
        with self.assertRaises(NotImplementedError):
            RoboMindAdapter().load("/tmp")

    def test_registry_contains_all(self):
        names = [a.name for a in ADAPTERS]
        self.assertEqual(names, ["LeRobot", "RLDS(OXE)", "RoboMind"])


if __name__ == "__main__":
    unittest.main()
