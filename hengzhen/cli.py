# -*- coding: utf-8 -*-
"""衡真 CLI：一条命令拉起。

  hengzhen detect <data_dir>            自动识别数据格式并打印适配留底
  hengzhen check <data_dir>             四查+五闸+跨源体检，输出 A/B/C/D 分级
  hengzhen inject <data_dir> -d D1 -r 0.1   反路注入单类缺陷并评估拦截
  hengzhen suite <data_dir>             全量反路套件（基线+D1–D8×三比例）
  hengzhen gbz <data_dir>               GB/Z 218.1-2026 条款级检查组
  hengzhen report <data_dir> -o r.json 出生留底+体检+分级+口径三元组统一报告

数据加载自动识别格式：LeRobot 目录（info.json/info_v30.json）走适配器，
其余回退正典 parquet 加载器；识别结果随输出留底。
跨源冗余映射经抽样实证通过才启用，核验随适配留底可复算。
"""
from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .adapters import load_auto
from .checkers import run_all
from .cross_source import CrossSourceGroup, chk_cross_source
from .evaluate import run_suite
from .gbz import run_gbz
from .grading import grade
from .report import build_report, save_report


def _groups_from_meta(meta):
    return [CrossSourceGroup.from_dict(g) for g in (meta.cross_groups or [])]


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="hengzhen", description="具身智能数据验真模块")
    p.add_argument("--version", action="version", version=f"hengzhen {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_data(sp):
        sp.add_argument("data_dir", help="数据目录（LeRobot 或扁平 parquet）")
        sp.add_argument("--semantics", default="absolute-teleop",
                        help="动作语义声明（默认 absolute-teleop；增量动作用 incremental-delta）")

    sp_det = sub.add_parser("detect", help="自动识别数据格式并打印适配留底")
    sp_det.add_argument("data_dir", help="数据目录（LeRobot 或扁平 parquet）")
    add_data(sub.add_parser("check", help="四查+五闸+跨源体检与分级"))
    sp_inj = sub.add_parser("inject", help="反路注入单类缺陷并评估")
    add_data(sp_inj)
    sp_inj.add_argument("-d", "--defect", required=True,
                        choices=sorted(["D1时间戳非单调", "D2节拍抖动", "D3关节越界", "D4NaN",
                                        "D5完全重复帧", "D6字段缺失", "D7动作篡改", "D8同步伪造"]))
    sp_inj.add_argument("-r", "--rate", type=float, default=0.1)
    sp_inj.add_argument("--seed", type=int, default=20261206)
    add_data(sub.add_parser("suite", help="全量反路套件"))
    add_data(sub.add_parser("gbz", help="GB/Z 218.1-2026 条款级检查组"))
    sp_rep = sub.add_parser("report", help="统一报告")
    add_data(sp_rep)
    sp_rep.add_argument("-o", "--out", default="hengzhen_report.json")
    sp_rep.add_argument("--source", default="")
    sp_rep.add_argument("--license-note", default="")
    sp_rep.add_argument("--trust-basis", default="")

    args = p.parse_args(argv)
    df, meta = load_auto(args.data_dir)
    groups = _groups_from_meta(meta)

    if args.cmd == "detect":
        print(json.dumps(meta.to_dict(), ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "check":
        if meta.adapter != "canonical":
            print(f"[适配] {meta.adapter} {meta.codebase_version} ｜ "
                  f"state={meta.state_col} action={meta.action_col} ｜ "
                  f"{meta.files} 文件 {meta.frames} 帧")
        results = run_all(df, action_semantics=args.semantics)
        cross = chk_cross_source(df, groups) if groups else None
        if cross is not None:
            results["跨源一致"] = cross
        for n, r in results.items():
            t = r.triplet()
            print(f"[{r.layer}] {n}: {r.hits} 帧 ｜ {t['指标']} ｜ {t['阈值']}")
        g = grade(results, len(df))
        print(f"分级: {g['等级']} ｜ 缺陷密度 {g['缺陷密度']} ｜ 短板 {len(g['短板清单'])} 项")
        four = [r.hits for n, r in results.items() if r.layer == "物理一致性四查"]
        ok = all(h == 0 for h in four)
        print("VERDICT:", "CLEAN" if ok else "VIOLATIONS")
        return 0 if ok else 1

    if args.cmd == "inject":
        from .evaluate import evaluate_defect
        out = evaluate_defect(df, args.defect, args.rate, seed=args.seed,
                              action_semantics=args.semantics)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "suite":
        out = run_suite(df, action_semantics=args.semantics)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "gbz":
        out = run_gbz(df, args.data_dir, action_semantics=args.semantics,
                      cross_groups=meta.cross_groups or None)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "report":
        rep = build_report(df, args.data_dir, action_semantics=args.semantics,
                           source=args.source, license_note=args.license_note,
                           trust_basis=args.trust_basis)
        rep["适配留底"] = meta.to_dict()
        results = run_all(df, action_semantics=args.semantics)
        cross = chk_cross_source(df, groups) if groups else None
        if cross is not None:
            results["跨源一致"] = cross
        rep["可信度分级"] = grade(results, len(df))
        sha = save_report(rep, args.out)
        print(f"saved {args.out}")
        print(f"report_sha256: {sha}")
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
