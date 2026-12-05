# -*- coding: utf-8 -*-
"""衡真统一报告：出生留底 + 四查五闸 + 口径三元组，一份 JSON 可复算。"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from . import __version__
from .checkers import run_all
from .loaders import fingerprint, provenance


def build_report(df, data_dir: str, action_semantics: str = "absolute-teleop",
                 source: str = "", license_note: str = "", trust_basis: str = "") -> dict:
    eps_results = run_all(df, action_semantics=action_semantics)
    return {
        "tool": "hengzhen",
        "version": __version__,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "出生留底": fingerprint(data_dir),
        "来源登记": provenance(source, license_note, trust_basis),
        "action_semantics": action_semantics,
        "checks": {n: r.to_dict() for n, r in eps_results.items()},
        "边界口径": "物理检查只保文件内部质量；真实性基于对来源的信任；"
                    "同步伪造（D8）不可见，不说绝对防假。",
    }


def save_report(report: dict, path: str) -> str:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return path
