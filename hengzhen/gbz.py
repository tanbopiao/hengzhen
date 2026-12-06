# -*- coding: utf-8 -*-
"""衡真国标检查组：GB/Z 218.1-2026 条款落成可复算检查项。

设计纪律（方向四，v0.3）：
- 条款映射来自 3169627 线备料（openstd 免费在线预览全文级转写，要点转述
  非原文，引用以正式出版文本为准）；
- 每条相关条款对应一个可复算检查项：实跑条款给真实命中数，留底/机制条款
  给证据指针，让「符合国标」从声明变成实跑证据；
- 覆盖度如实标注：标准无数值域显式校验条款（6.2.3.4 e) 仅附带表述），
  本方法数值域查项是标准缺口补齐；分级降级与机制反路验证是标准之外的增量。
"""
from __future__ import annotations

from . import __version__
from .checkers import run_all
from .loaders import fingerprint

# 条款 -> 检查项映射。type: 实跑（跑检查器出数）/ 留底（核验留底证据）/ 机制（机制同构说明）
GBZ_CLAUSES = (
    {"clause": "6.1.1 e)", "要求": "上下文元数据（场景、描述、采集者、配置）",
     "检查项": "出生留底", "type": "留底", "operator": "fingerprint+provenance"},
    {"clause": "6.1.1 g)", "要求": "记录观测数据+执行器动作数据",
     "检查项": "状态/动作列完备", "type": "实跑", "operator": "chk_format",
     "checks": ("格式",)},
    {"clause": "6.2.2.3", "要求": "无中断跳跃、相邻帧间隔稳定（抖动≤采样周期10%）",
     "检查项": "时间戳单调+节拍", "type": "实跑", "operator": "chk_nonmono+chk_jitter",
     "checks": ("时间戳单调", "节拍")},
    {"clause": "6.2.1.2", "要求": "跨模态时间戳同步误差≤5ms",
     "检查项": "节拍±5ms（单源代理口径，跨模态对齐需多模态数据）",
     "type": "实跑", "operator": "chk_jitter", "checks": ("节拍",)},
    {"clause": "6.2.3.4 e)", "要求": "轨迹符合动力学模型、不超限位",
     "检查项": "数值域（标准无显式校验条款，本方法补齐标准缺口）",
     "type": "实跑", "operator": "chk_range", "checks": ("数值域",)},
    {"clause": "6.2.2.1", "要求": "核心字段缺失率<5%、一般字段<20%",
     "检查项": "NaN+字段完备", "type": "实跑", "operator": "chk_nan+chk_field",
     "checks": ("NaN", "字段完备")},
    {"clause": "6.2.4", "要求": "数据/任务/逻辑一致性",
     "检查项": "去重+动作一致+跨源一致（如有映射）", "type": "实跑",
     "operator": "chk_dup+chk_track+chk_cross_source",
     "checks": ("去重", "动作一致", "跨源一致")},
    {"clause": "6.2.7 b)", "要求": "授权/采集记录留存，来源可追溯可核查",
     "检查项": "来源登记", "type": "留底", "operator": "provenance"},
    {"clause": "7.2.2.1", "要求": "自动化检查+人工抽样复核",
     "检查项": "口径三元组统一报告", "type": "机制", "operator": "report.build_report"},
    {"clause": "7.2.1.1", "要求": "相同初始条件多次独立执行、结果可比对",
     "检查项": "可复算（与本方法同构）", "type": "机制", "operator": "口径三元组"},
    {"clause": "7.2.4.3", "要求": "主观+自动双路判分",
     "检查项": "正路/反路双口径（与本方法同构）", "type": "机制", "operator": "run_suite"},
)

# 标准之外的明确增量（如实标注，不冒充标准要求）
GBZ_INCREMENTS = (
    {"项": "关节角度数值域显式校验", "说明": "标准仅 6.2.3.4 e) 附带「不超限位」表述，"
     "无独立校验条款与阈值；本方法数值域查项（|q|≤π 可配置）为缺口补齐"},
    {"项": "分级降级裁决规则", "说明": "标准只给指标与阈值，未规定「任一不过即降级」；"
     "本方法 grading 短板定级为标准之外增量"},
    {"项": "机制自身的反路验证", "说明": "标准 7.2 各条是「验数据」的方法，不是「验机制」的方法；"
     "本方法反路注入 D1–D8 为标准空白"},
    {"项": "内容指纹/防替换锚定", "说明": "出生留底的文件哈希指纹标准未要求"},
)


def run_gbz(df, data_dir: str, action_semantics: str = "absolute-teleop",
            cross_groups=None) -> dict:
    """跑国标检查组：每条映射条款给出实跑证据或证据指针。"""
    results = run_all(df, action_semantics=action_semantics)
    cross = None
    if cross_groups:
        from .cross_source import chk_cross_source
        from .cross_source import CrossSourceGroup
        groups = [CrossSourceGroup.from_dict(g) for g in cross_groups]
        cross = chk_cross_source(df, groups)
    fp = fingerprint(data_dir)

    def hits(*names):
        return sum(results[n].hits for n in names if n in results)

    out = {
        "tool": "hengzhen", "version": __version__,
        "standard": "GB/Z 218.1-2026《人工智能 具身智能数据质量规范 第1部分：真实数据》",
        "口径声明": "条款内容为 openstd 在线预览要点转述，非标准原文；"
                    "映射与覆盖度以正式出版文本为准。",
        "出生留底": {"dataset_sha256": fp["dataset_sha256"], "frames": fp["frames"]},
        "clauses": [],
        "标准外增量": GBZ_INCREMENTS,
    }
    for c in GBZ_CLAUSES:
        entry = {"条款": c["clause"], "要求要点": c["要求"],
                 "检查项": c["检查项"], "类型": c["type"], "算子": c["operator"]}
        if c["type"] == "实跑":
            checks = c.get("checks")
            if checks:
                # 显式映射优先：按检查名精确取命中数，不做子串猜测
                n = sum(results[k].hits for k in checks if k in results)
                if "跨源一致" in checks and cross is not None:
                    n += cross.hits
            else:
                n = {"时间戳单调+节拍": hits("时间戳单调", "节拍"),
                     "NaN+字段完备": hits("NaN", "字段完备"),
                     "去重+动作一致+跨源一致（如有映射）": hits("去重", "动作一致") + (cross.hits if cross else 0),
                     }.get(c["检查项"])
            entry["命中帧数"] = n
            entry["判定"] = "PASS" if n == 0 else "HIT"
        else:
            entry["证据"] = ("出生留底 dataset_sha256=" + fp["dataset_sha256"][:16] + "…"
                             if c["type"] == "留底" else
                             "口径三元组随每项检查结果输出，报告可复算")
        out["clauses"].append(entry)
    out["边界"] = ("物理检查只保文件内部质量；真实性基于对来源的信任；"
                   "同步伪造（D8）单源不可见，跨源冗余可部分收窄（覆盖度如实标注）。")
    return out
