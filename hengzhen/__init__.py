# -*- coding: utf-8 -*-
"""衡真（hengzhen）——具身智能数据验真模块。

四层机制算子化：出生留底、物理一致性四查、加工可回溯（口径三元组）、
机制本身要被验（反路注入 D1–D8、拦截率评估、短板定级）。
v0.2 起支持数据集适配器：LeRobot v2.x/v3.0 自动识别归一，RLDS/RoboMind 占位。
"""
__version__ = "0.2.0"

from .adapters import ADAPTERS, AdapterMeta, LeRobotAdapter, detect_format, load_auto
from .checkers import CheckResult, run_all
from .evaluate import evaluate_defect, run_suite
from .injectors import INJECTORS, inject
from .loaders import fingerprint, load_parquet_dir, provenance

__all__ = [
    "CheckResult", "run_all", "evaluate_defect", "run_suite",
    "INJECTORS", "inject", "fingerprint", "load_parquet_dir", "provenance",
    "ADAPTERS", "AdapterMeta", "LeRobotAdapter", "detect_format", "load_auto",
    "__version__",
]
