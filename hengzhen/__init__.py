# -*- coding: utf-8 -*-
"""衡真（hengzhen）——具身智能数据验真模块。

四层机制算子化：出生留底、物理一致性四查、加工可回溯（口径三元组）、
机制本身要被验（反路注入 D1–D8、拦截率评估、短板定级）。
v0.2 起支持数据集适配器：LeRobot v2.x/v3.0 自动识别归一，RLDS/RoboMind 占位。
v0.3 起支持增量动作语义（incremental-delta 积分口径）、跨源一致性检查
（收窄 D8 边界，覆盖度如实标注）、A/B/C/D 分级刻度、GB/Z 218.1 条款检查组。
v0.4 起 CI 化：本仓单测流水线＋数据集体检可复用工作流（workflow_call），
任何数据集仓库引用即可把验真体检进流水线。
"""
__version__ = "0.4.0"

from .adapters import ADAPTERS, AdapterMeta, LeRobotAdapter, detect_format, load_auto
from .checkers import CheckResult, run_all
from .cross_source import (CrossSourceGroup, chk_cross_source,
                           d8_narrowing_experiment, verify_group)
from .evaluate import evaluate_defect, run_suite
from .gbz import run_gbz
from .grading import grade
from .injectors import INJECTORS, inject
from .loaders import fingerprint, load_parquet_dir, provenance

__all__ = [
    "CheckResult", "run_all", "evaluate_defect", "run_suite",
    "INJECTORS", "inject", "fingerprint", "load_parquet_dir", "provenance",
    "ADAPTERS", "AdapterMeta", "LeRobotAdapter", "detect_format", "load_auto",
    "CrossSourceGroup", "chk_cross_source", "d8_narrowing_experiment", "verify_group",
    "run_gbz", "grade",
    "__version__",
]
