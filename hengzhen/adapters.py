# -*- coding: utf-8 -*-
"""衡真数据集适配器：把不同格式的具身智能数据集归一到正典 schema。

正典 schema（与 loaders.DEFAULT_COLUMNS 一致）：
  timestamp / episode_index / frame_index / state(向量) / action(向量) / skill / action_text

设计纪律：
- 适配器只做「归一」，不做「美化」：字段缺失如实保留，让检查器如实命中；
  任务文本仅在 parquet 完全没有该列时才从 episodes 清单回填，回填来源留底；
- 动作语义必须显式声明，适配器自动发现的信息（fps/特征映射/关节数）全部留底，
  不替调用方声明语义——未核实的语义声明等于没有声明（恒真式假安心由此生）；
- RLDS（OXE）与 RoboMind 仅注册占位：依赖重、候令后再实现，不假装支持。
"""
from __future__ import annotations

import glob
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from . import config as C
from .loaders import load_parquet_dir

# ---- LeRobot 关节特征候选（按优先级，实际以 parquet 列为准） ----
# v2.x 与 v3.0 均用 observation.state.joint.position；部分 v3.0 变体
# （如 AgiBot World v3.0）另列 observation.state.joint.current_value。
STATE_CANDIDATES = (
    "observation.state.joint.position",
    "observation.state.joint.current_value",
)
ACTION_CANDIDATES = (
    "action.joint.position",
    "action.joint.current_value",
)

INFO_FILES = ("info.json", "info_v30.json")

# AgiBot v3.0 跨源冗余列（组合向量 + 子特征副本），存在且映射实证通过才保留
REDUNDANT_COLS = (
    "observation.state", "observation.state.head.position",
    "observation.state.effector.position", "observation.state.waist.position",
    "action", "action.head.position", "action.effector.position",
    "action.waist.position", "action.robot.velocity",
)


@dataclass
class AdapterMeta:
    """适配器自动发现的信息留底：格式、映射与来源，随报告可复算。"""

    adapter: str                      # 适配器名（"LeRobot" / "canonical" / ...）
    codebase_version: str = ""        # 数据集自报版本（如 v3.0）
    fps: float | None = None          # 自动发现的节拍
    n_joints: int | None = None       # 自动发现的关节维度
    state_col: str = ""               # 实际采用的状态列
    action_col: str = ""              # 实际采用的动作列
    task_source: str = ""             # 任务文本来源（parquet 列名或 episodes 清单）
    files: int = 0                    # 实际读取的 parquet 文件数
    frames: int = 0                   # 归一后帧数
    cross_groups: list = field(default_factory=list)  # 已实证的跨源冗余映射（dict 列表）
    notes: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "adapter": self.adapter,
            "codebase_version": self.codebase_version,
            "fps": self.fps,
            "n_joints": self.n_joints,
            "state_col": self.state_col,
            "action_col": self.action_col,
            "task_source": self.task_source,
            "files": self.files,
            "frames": self.frames,
            **({"cross_groups": self.cross_groups} if self.cross_groups else {}),
            **({"notes": self.notes} if self.notes else {}),
        }


class BaseAdapter:
    """适配器基类：detect 判格式，load 归一到正典 schema。

    子类实现 detect(data_dir) 与 load(data_dir) -> (df, AdapterMeta)。
    """

    name = "base"

    def detect(self, data_dir: str) -> bool:  # pragma: no cover - 接口声明
        raise NotImplementedError

    def load(self, data_dir: str):  # pragma: no cover - 接口声明
        raise NotImplementedError


class LeRobotAdapter(BaseAdapter):
    """LeRobot v2.x / v3.0 数据集适配器。

    自动发现：info.json（或 info_v30.json）里的 fps、特征表、data_path 模板；
    episodes*.jsonl 里的任务文本（仅在 parquet 无文本列时回填）。
    列名以 parquet 实际列为准：v2.x 与 v3.0 特征名并存时按候选优先级取交集。
    """

    name = "LeRobot"

    # ---- 发现 ----

    def _read_info(self, data_dir: str) -> dict | None:
        for name in INFO_FILES:
            p = Path(data_dir) / name
            if not p.is_file():
                continue
            try:
                info = json.loads(p.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            if isinstance(info, dict) and isinstance(info.get("features"), dict):
                return info
        return None

    def detect(self, data_dir: str) -> bool:
        return self._read_info(data_dir) is not None

    def _find_parquets(self, data_dir: str, info: dict) -> list[str]:
        """按 data_path 模板找文件；模板落空则递归兜底。"""
        files: list[str] = []
        pattern = info.get("data_path")
        if pattern:
            glob_pat = re.sub(r"\{[^}]*\}", "*", pattern)
            files = sorted(glob.glob(str(Path(data_dir) / glob_pat)))
        if not files:
            files = sorted(glob.glob(str(Path(data_dir) / "**" / "*.parquet"),
                                     recursive=True))
        return files

    def _pick_column(self, candidates, info_features: dict, parquet_cols) -> str:
        """候选优先级 × info 特征表 × parquet 实际列，三方取交集。"""
        cols = set(parquet_cols)
        for c in candidates:
            if c in cols and (not info_features or c in info_features):
                return c
        for c in candidates:
            if c in cols:
                return c
        raise ValueError(
            f"未找到关节特征列：候选 {list(candidates)} 均不在 parquet 列中"
            f"（实际列 {sorted(cols)[:8]}...）。适配器不猜列名，请核对数据集。")

    def _episode_tasks(self, data_dir: str) -> dict:
        """episodes*.jsonl -> {episode_index: 首个任务文本}。"""
        tasks: dict = {}
        for p in sorted(Path(data_dir).glob("episodes*.jsonl")):
            try:
                for line in p.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    rec = json.loads(line)
                    ep = rec.get("episode_index")
                    ts = rec.get("tasks") or []
                    if ep is not None and ts:
                        tasks[ep] = str(ts[0])
            except (json.JSONDecodeError, OSError):
                continue
        return tasks

    # ---- 加载 ----

    def load(self, data_dir: str):
        info = self._read_info(data_dir)
        if info is None:
            raise ValueError(f"{data_dir} 下未发现 LeRobot info.json / info_v30.json")
        files = self._find_parquets(data_dir, info)
        if not files:
            raise FileNotFoundError(f"{data_dir} 按模板与递归均未找到 parquet 文件")

        # 首个文件读列，确定实际可用的特征列
        head = pd.read_parquet(files[0])
        state_col = self._pick_column(STATE_CANDIDATES, info["features"], head.columns)
        action_col = self._pick_column(ACTION_CANDIDATES, info["features"], head.columns)

        need = [C.COL_TS, C.COL_EP, C.COL_FRAME, state_col, action_col]
        have_text = [f for f in C.TEXT_FIELDS if f in head.columns]
        # 跨源冗余列：存在才读，映射实证通过才声明（不猜映射）
        redundant_present = [c for c in REDUNDANT_COLS if c in head.columns]
        need += [c for c in redundant_present if c not in need]
        frames = []
        for f in files:
            d = pd.read_parquet(f, columns=need + have_text)
            frames.append(d)
        df = pd.concat(frames, ignore_index=True)

        for missing in (C.COL_TS, C.COL_EP, C.COL_FRAME):
            if missing not in df.columns:
                raise ValueError(f"LeRobot 数据缺少必需列 {missing}，无法体检")

        # 任务文本：parquet 有列则如实保留；整列缺失才从 episodes 清单回填
        notes = []
        task_source = ",".join(have_text) if have_text else ""
        for f in C.TEXT_FIELDS:
            if f in df.columns:
                continue
            tasks = self._episode_tasks(data_dir)
            df[f] = df[C.COL_EP].map(tasks).fillna("")
            task_source = (task_source + "+" if task_source else "") + f"episodes清单:{f}"
            notes.append(f"{f} 列 parquet 缺失，已从 episodes 清单回填（回填口径留底）")

        df[C.COL_TS] = df[C.COL_TS].astype(float)
        # 正典列名对齐：先改名再转向量，避免原列名与正典名冲突
        df = df.rename(columns={state_col: C.COL_STATE, action_col: C.COL_ACTION})
        df[C.COL_STATE] = df[C.COL_STATE].apply(np.asarray)
        df[C.COL_ACTION] = df[C.COL_ACTION].apply(np.asarray)

        n_joints = None
        feat = info["features"].get(state_col) or {}
        shape = feat.get("shape") or []
        if shape:
            n_joints = int(shape[0])

        # 跨源冗余映射：抽样实证通过才声明（零误差才认，核验随留底可复算）
        cross_groups: list = []
        if len(redundant_present) == len(REDUNDANT_COLS):
            from .cross_source import AGIBOT_V3_ACTION, AGIBOT_V3_STATE, verify_group
            for group in (AGIBOT_V3_STATE, AGIBOT_V3_ACTION):
                err = verify_group(df, group)
                if err <= group.tol:
                    cross_groups.append(group.to_dict())
                else:
                    notes.append(
                        f"跨源映射 {group.name} 抽样核验未过（max err {err:.2e}），"
                        "不声明、不启用跨源检查。")
        meta = AdapterMeta(
            adapter=self.name,
            codebase_version=str(info.get("codebase_version", "")),
            fps=info.get("fps"),
            n_joints=n_joints,
            state_col=state_col,
            action_col=action_col,
            task_source=task_source,
            files=len(files),
            frames=len(df),
            cross_groups=cross_groups,
            notes=notes,
        )
        return df, meta


class RLDSAdapter(BaseAdapter):
    """RLDS（OXE）适配器占位：依赖 tensorflow_datasets，候令后再实现。

    不假装支持：detect 恒 False，load 显式拒绝。占位是为了让注册表
    和文档如实反映「规划中」与「已实现」的边界。
    """

    name = "RLDS(OXE)"

    def detect(self, data_dir: str) -> bool:
        return False

    def load(self, data_dir: str):
        raise NotImplementedError(
            "RLDS(OXE) 适配器为占位：依赖 tensorflow_datasets 较重，候令后再实现。")


class RoboMindAdapter(BaseAdapter):
    """RoboMind 适配器占位：格式核对候令后再实现，不假装支持。"""

    name = "RoboMind"

    def detect(self, data_dir: str) -> bool:
        return False

    def load(self, data_dir: str):
        raise NotImplementedError("RoboMind 适配器为占位：格式核对候令后再实现。")


ADAPTERS = (LeRobotAdapter(), RLDSAdapter(), RoboMindAdapter())


def detect_format(data_dir: str) -> BaseAdapter | None:
    """按注册顺序探测格式，返回命中的适配器；无命中返回 None。"""
    for adapter in ADAPTERS:
        if adapter.detect(data_dir):
            return adapter
    return None


def load_auto(data_dir: str):
    """自动识别格式加载：命中适配器用适配器，否则回退正典加载器。

    返回 (df, AdapterMeta|None)；正典路径 meta.adapter = "canonical"。
    """
    adapter = detect_format(data_dir)
    if adapter is not None:
        return adapter.load(data_dir)
    df = load_parquet_dir(data_dir)
    meta = AdapterMeta(
        adapter="canonical", files=len(glob.glob(str(Path(data_dir) / "*.parquet"))),
        frames=len(df),
    )
    return df, meta
