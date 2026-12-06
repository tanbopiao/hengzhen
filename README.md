# 衡真 hengzhen

> 具身智能数据验真模块——给具身数据装一把可复算的尺子。

| 项 | 内容 |
|---|---|
| 能力 | 数据集适配器（LeRobot v2.x/v3.0 自动识别）、出生留底、物理一致性四查、五道闸、口径三元组、反路注入 D1–D8 与拦截率评估 |
| 来源 | 《具身智能数据可信度评估方法》（huodouai.com/articles/embodied-data-trustworthiness-method-20261206.html）四层机制的算子化落地 |
| 语言 | 纯 Python（numpy / pandas / pyarrow） |
| 许可 | MIT |
| 状态 | v0.2.0 |

## 一条命令拉起

```bash
# 识别数据格式并打印适配留底（格式/版本/特征映射/关节数/帧数）
hengzhen detect <data_dir>

# 体检：四查 + 五闸（四查有命中退出码 1，全净输出 CLEAN）
hengzhen check <data_dir>

# 反路注入：单类缺陷评估拦截率与归因
hengzhen inject <data_dir> -d D1时间戳非单调 -r 0.1

# 全量反路套件：正路基线 + D1–D8 × 三比例
hengzhen suite <data_dir>

# 统一报告：出生留底 + 来源登记 + 全部检查（每项带口径三元组）
hengzhen report <data_dir> -o report.json --source "cadene/agibot_alpha_v30" \
  --license-note "见数据集官方页" --trust-basis "公开遥操作录制"
```

也可作为库调用：`from hengzhen import run_all, run_suite, fingerprint, load_auto`。

## 数据集适配器（v0.2）

`hengzhen/adapters.py`：把不同格式的具身数据集归一到正典 schema，`check / suite /
inject / report` 全部自动识别格式，无需手工转换。

- **LeRobot v2.x / v3.0（已实现）**：从 `info.json` / `info_v30.json` 自动发现
  fps、特征表、data_path 模板；关节列按候选优先级取交集（v2.x 与 v3.0 特征名
  并存时以 parquet 实际列为准）；任务文本仅在 parquet 无文本列时从 episodes
  清单回填，回填口径留底。适配留底（`hengzhen detect`）随报告可复算。
- **RLDS（OXE）/ RoboMind（占位）**：依赖重、候令后再实现，不假装支持——
  detect 恒不命中，load 显式拒绝。

适配器纪律：只做归一、不做美化（字段缺失如实保留让检查器如实命中）；
自动发现的信息全部留底；动作语义仍须显式声明，适配器不替调用方背书。

## 四层机制 → 算子对照

| 方法文机制 | 模块算子 |
|---|---|
| ① 出生留底（源头锚） | `loaders.fingerprint`（文件哈希+帧数+schema）、`loaders.provenance`（来源/许可/信任基础） |
| ② 物理一致性四查 | `checkers.chk_nonmono / chk_jitter / chk_range / chk_nan`（时间戳单调、节拍±5ms、数值域 \|q\|≤π、NaN） |
| ③ 加工可回溯 | 每个检查结果携带口径三元组（指标/范围/阈值），`report.build_report` 统一出报告 |
| ④ 机制本身要被验 | `injectors` D1–D8 反路注入、`evaluate.run_suite` 拦截率与归因（毛/净双口径）、体检判定（`hengzhen check` 的 VERDICT 与退出码，四查零命中为 CLEAN） |

## 五道闸

格式（维度正确）、字段完备、数值范围（与查3同口径）、去重（相邻帧状态逐位全等）、动作一致（|a−s|≤1e-3 rad）。

**恒真式教训已内建**：动作一致检查要求显式声明动作语义（`action_semantics`）。
库与 CLI 的默认值 `absolute-teleop` 仅对应已核实口径（AgiBot 遥操作录制，action 与
state 同源逐位相等）；**换数据集前必须重新核实动作语义**——对同源录制字段做一致性
检查而不核实语义是恒真式，不是有效检查（教训来自 2026-11-29 真实数据实跑：未声明
语义的检查只会给出 0 误差的假安心）。

## 实测战绩（正路基线，2026-11-29 留档口径）

AgiBot World Alpha（cadene/agibot_alpha_v30，267 轨迹、388,683 帧、14 关节、30Hz）：

- 时间戳单调 / 节拍 / 数值域 / NaN / 格式 / 动作一致：**0 命中**
- 去重闸：**202 帧**完全重复
- 字段完备闸：**50,117 帧**（12.9%，skill/任务文本原生缺失）

> 口径注记：本模块字段完备闸为**并集口径**（skill 或任务文本任一缺失的帧，
> 50,117 帧）；方法文与 2026-11-29 留档中五道闸「字段完备」数为**逐字段求和
> 口径**（100,234 帧，25.8%）。两口径描述同一批原生缺失，复算时请对准口径。

反路拦截（2026-12-06 实验口径，毛/净双口径并列）：
七类单侧缺陷（D1–D7）**毛检出 100%**（链式注入消除碰撞伪影；留档实验为
92.6%–100%，不足百系未排序注入的碰撞，非漏检）；**D8 动作与状态同步伪造
（域内 +0.2 rad）净检出 0**（毛检出 12.98%–13.08%，经归因全部为原生字段
缺失帧与注入帧的随机重叠，native_overlap 已逐项列出）——设计边界实证：
物理检查只保文件内部质量，防伪靠源头锚，不说绝对防假。

## 边界口径

- 物理检查只验证文件内部质量；**真实性基于对来源的信任**，留底备查而非绝对防假。
- 同步伪造（D8）对本模块全部检查不可见，属设计边界，如实声明。
- 「可复算」指结果携带口径三元组、可供审计与复算；全量第三方复现依赖工具链开放程度。

## 测试

```bash
python -m unittest discover -s tests            # 合成数据单测（含适配器）
HENGZHEN_REAL_DATA=<agibot_sample目录> python -m unittest tests.test_real_smoke  # 真实数据冒烟
```

v0.2 适配器冒烟（2026-12-06）：真实 AgiBot World Alpha 样本上，LeRobot 适配器
自动识别 v3.0 并归一，正路基线逐项复现（去重 202、字段完备 50,117、其余 0），
与正典加载器逐项等价。
