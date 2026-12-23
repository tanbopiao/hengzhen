# 衡真 hengzhen

[中文](README.md) | English

> 具身智能数据验真模块——给具身数据装一把可复算的尺子。

> 保存网络锚点：[github.com/tanbopiao](https://github.com/tanbopiao)（网络枢纽）· [huodouai.com](https://huodouai.com)（维护者站点）· 对齐收编网络装修标准
| 项 | 内容 |
|---|---|
| 能力 | 数据集适配器（LeRobot v2.x/v3.0 自动识别）、出生留底、物理一致性四查、五道闸、增量动作语义、跨源一致性检查、A/B/C/D 可信度分级、GB/Z 218.1 条款检查组、口径三元组、反路注入 D1–D8 与拦截率评估 |
| 来源 | 《具身智能数据可信度评估方法》（huodouai.com/articles/embodied-data-trustworthiness-method-20261206.html）四层机制的算子化落地 |
| 语言 | 纯 Python（numpy / pandas / pyarrow） |
| 许可 | MIT |
| 状态 | v0.5.0 |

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

# GB/Z 218.1-2026 条款检查组：每条相关条款出实跑证据或证据指针
hengzhen gbz <data_dir>
```

也可作为库调用：`from hengzhen import run_all, run_suite, fingerprint, load_auto`。

## v0.5 新增能力：口径审计三件套

- **报告自带 SHA256**：`hengzhen report` 落盘时注入 `report_sha256` 字段——对
  报告正文（不含该字段本身）的规范 JSON（键排序、UTF-8）计算。哈希锚定的是
  「这一份报告」（正文含生成时间戳，同一数据两次生成的报告哈希不同，属设计使然）；
  数据本身的锚仍由「出生留底」fingerprint 承担。任何等级引用可回溯到带哈希的
  原始证据，重算核验：去掉 `report_sha256` 字段后对正文重算哈希应与字段值一致。
- **例外进 schema**：检查结果可携带 `exceptions` 结构化清单（每条三字段：
  适用条件/豁免口径/依据），已知设计边界（如 D8 同步伪造不可见）随检查结果
  留档，机器可读，不靠文档披露。
- **判分口径版本化**：分级输出携带 `口径版本`（`hengzhen-caliber/0.5.0`）与
  `口径快照哈希`；口径任何变更须递增版本号并留存旧快照，禁止原地改写。
  0.5.0 权重与分档阈值与 0.4.0 完全一致（无口径变化，变更记录见
  `grading.CALIBER_CHANGELOG`）。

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

## v0.3 新增能力

- **增量动作语义**：`incremental` 语义须显式声明积分口径后比对
  （`state[t]+action[t]=state[t+1]`，末帧无后继不计入）；未声明口径显式拒绝，
  防恒真式假安心。
- **跨源一致性检查**（`hengzhen/cross_source.py`）：同一物理量在数据集中的
  多个副本（组合向量 ↔ 子特征切片）逐帧比对。映射不猜——加载时抽样核验，
  零误差才声明 `cross_groups`，核验结果随适配留底可复算。
- **A/B/C/D 可信度分级**（`hengzhen/grading.py`）：命中按严重度加权
  （critical 一票降 D；major 权重 3；minor：去重 2/字段完备 1），
  缺陷密度=Σ(权重×命中)/总帧，A=0 / B<1% / C<5% / D≥5% 或 critical 命中；
  短板清单逐项携带口径三元组。
- **GB/Z 218.1-2026 条款检查组**（`hengzhen/gbz.py`）：11 条相关条款
  每条出实跑证据或证据指针，`hengzhen gbz` 一条命令；标准外增量四项
  如实标注，不冒充标准要求。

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

**v0.3 跨源收窄实证**（真实 AgiBot World Alpha 388,683 帧，rates 0.05/0.10/0.20）：
D8 部分同步伪造（只改独立列、组合向量副本未同步）跨源**毛检出 100%**
（净 86.88%–86.98%，差额为正路基线与注入帧的随机重叠）；D8+ 全副本同步
伪造（全部冗余副本一致改）**净检出 0%**（毛 12.96%–13.06% 经归因全部为
原生字段缺失帧重叠）。覆盖度边界如实标注：跨源收窄的是「漏改副本」的
伪造，全副本一致伪造仍不可见，不说绝对防假。

## CI 化（v0.4）

- **本仓流水线**：`.github/workflows/ci.yml`——Python 3.10/3.11/3.12 矩阵，
  装依赖跑全量合成单测；真实数据不入仓，冒烟用 `HENGZHEN_REAL_DATA` 本地跑。
- **数据集体检可复用工作流**：`.github/workflows/reusable-hengzhen-check.yml`
  （`workflow_call`）——任何数据集仓库引用即可把验真体检进流水线：
  自动识别格式（detect 留底）→ 四查五闸跨源体检与分级（四查有命中退出码 1，
  流水线变红）→ GB/Z 218.1 条款报告 → 报告 artifact 留档。
  调用示例见 `examples/caller-check.yml`。
- 口径提醒：`action_semantics` 必须按数据集重新核实，默认值仅对应
  AgiBot 遥操作同源录制口径，不是免检通行证。

## 边界口径

- 物理检查只验证文件内部质量；**真实性基于对来源的信任**，留底备查而非绝对防假。
- 同步伪造（D8）单源不可见；跨源冗余可部分收窄（漏改副本即被命中），
  全副本一致伪造仍不可见，覆盖度如实标注。
- 「可复算」指结果携带口径三元组、可供审计与复算；全量第三方复现依赖工具链开放程度。

## 测试

```bash
python -m unittest discover -s tests            # 合成数据单测（含适配器）
HENGZHEN_REAL_DATA=<agibot_sample目录> python -m unittest tests.test_real_smoke  # 真实数据冒烟
```

v0.2 适配器冒烟（2026-12-06）：真实 AgiBot World Alpha 样本上，LeRobot 适配器
自动识别 v3.0 并归一，正路基线逐项复现（去重 202、字段完备 50,117、其余 0），
与正典加载器逐项等价。

v0.3 冒烟（2026-12-06）：跨源两组映射抽样实证通过并声明，正路跨源检查零命中；
全量 38 例单测（含真实数据）全绿。

<!-- PORTAL:START (auto portal links, do not remove) -->

---

<p align="center">🧩 <a href="https://www.modelscope.cn/profile/zongyuanroot">魔搭 · ModelScope 作品页</a></p>
<!-- PORTAL:END -->


## Contact / 联系

- Email: [195162494@qq.com](mailto:195162494@qq.com)
- Website / 官网: [huodouai.com](https://www.huodouai.com)


## FAQ

**What is hengzhen?**
衡真 hengzhen (hengzhen) — bash. It is an original work of the tanbopiao preservation network, aligned with the network's curation standard and actively maintained.

**Who maintains this repository?**
The [tanbopiao preservation network](https://github.com/tanbopiao) — maintainer site: [huodouai.com](https://huodouai.com).

**Is this part of a larger network?**
Yes. It belongs to the [tanbopiao preservation network](https://github.com/tanbopiao), whose curation standard this repository follows; see [huodouai.com](https://huodouai.com) for the maintainer site.

## Agent 一键接入

```bash
hengzhen detect <data_dir>    # 识别数据格式并打印适配留底
```

- 自装手册：[docs/agent-setup.md](docs/agent-setup.md)
- 技能卡：[SKILL.md](SKILL.md)
