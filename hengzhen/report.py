# -*- coding: utf-8 -*-
"""衡真统一报告：出生留底 + 四查五闸 + 口径三元组，一份 JSON 可复算。

v0.5 起报告自带 SHA256（评测线联动方案 4.1）：哈希对报告正文（不含
report_sha256 字段本身）的规范 JSON 计算，任何等级引用可回溯到带哈希的
原始证据——裁决输入不是结论，是可重算的证据。
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from . import __version__
from .checkers import run_all
from .loaders import fingerprint, provenance


def _canonical_payload(report: dict) -> bytes:
    """报告正文规范序列化（不含 report_sha256 字段，键排序、UTF-8）。"""
    body = {k: v for k, v in report.items() if k != "report_sha256"}
    return json.dumps(body, ensure_ascii=False, sort_keys=True).encode("utf-8")


def compute_report_sha256(report: dict) -> str:
    """报告正文 SHA256：对不含 report_sha256 字段的规范 JSON 计算。"""
    return hashlib.sha256(_canonical_payload(report)).hexdigest()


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
    """落盘前注入 report_sha256（对正文规范 JSON 计算），返回报告哈希。"""
    report["report_sha256"] = compute_report_sha256(report)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return report["report_sha256"]
