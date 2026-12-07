# Hengzhen (衡真)

[中文](README.md) | English

> An embodied-AI data verification module — a recomputable ruler for embodied datasets.

| Item | Content |
|---|---|
| Capabilities | Dataset adapters (auto-detection for LeRobot v2.x/v3.0), birth provenance, four physical-consistency checks, five gates, incremental action semantics, cross-source consistency checks, A/B/C/D trust grading, GB/Z 218.1 clause check groups, caliber triples, and reverse-path injection D1–D8 with interception-rate evaluation |
| Origin | The operator-level implementation of the four-layer mechanism in "A Trustworthiness Evaluation Method for Embodied-AI Data" (huodouai.com/articles/embodied-data-trustworthiness-method-20261206.html) |
| Language | Pure Python (numpy / pandas / pyarrow) |
| License | MIT |
| Status | v0.4.0 |

## One-Command Start

```bash
# Detect the data format and print the adapter provenance record (format/version/feature mapping/joint count/frame count)
hengzhen detect <data_dir>

# Health check: four checks + five gates (exit code 1 on any check hit; prints CLEAN when all clear)
hengzhen check <data_dir>

# Reverse-path injection: evaluate interception rate and attribution for a single defect class
hengzhen inject <data_dir> -d D1时间戳非单调 -r 0.1

# Full reverse-path suite: clean baseline + D1–D8 × three ratios
hengzhen suite <data_dir>

# Unified report: birth provenance + source registration + all checks (each with a caliber triple)
hengzhen report <data_dir> -o report.json --source "cadene/agibot_alpha_v30" \
  --license-note "见数据集官方页" --trust-basis "公开遥操作录制"

# GB/Z 218.1-2026 clause check group: run evidence or evidence pointers for every relevant clause
hengzhen gbz <data_dir>
```

(Sample CLI values above — the defect class name and the `--license-note` / `--trust-basis` notes — are given in Chinese in the original; substitute your own.)

Also usable as a library: `from hengzhen import run_all, run_suite, fingerprint, load_auto`.

## Dataset Adapters (v0.2)

`hengzhen/adapters.py`: normalizes embodied datasets in different formats to a canonical schema. `check / suite / inject / report` all auto-detect the format — no manual conversion needed.

- **LeRobot v2.x / v3.0 (implemented)**: auto-discovers fps, the feature table, and data_path templates from `info.json` / `info_v30.json`; joint columns are taken as the intersection of candidate priorities (when v2.x and v3.0 feature names coexist, the actual parquet columns prevail); task text is backfilled from the episodes manifest only when the parquet has no text column, with the backfill caliber recorded. The adapter provenance record (`hengzhen detect`) is recomputable alongside the report.
- **RLDS (OXE) / RoboMind (placeholder)**: heavy dependencies; to be implemented after candidate approval — no pretend support. `detect` never matches; `load` explicitly refuses.

Adapter discipline: normalize only, never beautify (missing fields are kept as-is so checkers hit them honestly); everything auto-discovered is recorded; action semantics must still be declared explicitly — the adapter does not vouch for the caller.

## New in v0.3

- **Incremental action semantics**: the `incremental` semantics must be declared with its integration caliber before comparison (`state[t]+action[t]=state[t+1]`; the last frame has no successor and is excluded). Undeclared calibers are explicitly rejected, preventing tautological false reassurance.
- **Cross-source consistency check** (`hengzhen/cross_source.py`): frame-by-frame comparison of multiple copies of the same physical quantity in a dataset (combined vector ↔ sub-feature slices). Mappings are never guessed — sampled verification at load time; `cross_groups` is declared only at zero error, with the verification result recorded in the adapter provenance for recomputation.
- **A/B/C/D trust grading** (`hengzhen/grading.py`): hits are weighted by severity (critical drops to D outright; major weight 3; minor: dedup 2 / field completeness 1). Defect density = Σ(weight × hits) / total frames; A=0 / B<1% / C<5% / D≥5% or any critical hit. The weakness list carries a caliber triple on every item.
- **GB/Z 218.1-2026 clause check group** (`hengzhen/gbz.py`): for each of the 11 relevant clauses, run evidence or an evidence pointer, all via one command `hengzhen gbz`. The four additions beyond the standard are honestly labeled and never passed off as standard requirements.

## Four-Layer Mechanism → Operator Mapping

| Mechanism in the method paper | Module operators |
|---|---|
| ① Birth provenance (source anchor) | `loaders.fingerprint` (file hash + frame count + schema), `loaders.provenance` (source/license/trust basis) |
| ② Four physical-consistency checks | `checkers.chk_nonmono / chk_jitter / chk_range / chk_nan` (timestamp monotonicity, tick ±5ms, value domain \|q\|≤π, NaN) |
| ③ Traceable processing | Every check result carries a caliber triple (metric/range/threshold); `report.build_report` produces the unified report |
| ④ The mechanism itself must be verified | `injectors` D1–D8 reverse-path injection, `evaluate.run_suite` interception rate and attribution (gross/net dual calibers), health verdict (the VERDICT and exit code of `hengzhen check`; CLEAN when all four checks have zero hits) |

## Five Gates

Format (correct dimensions), field completeness, value range (same caliber as check 3), dedup (adjacent-frame states bit-identical), action consistency (\|a−s\|≤1e-3 rad).

**The tautology lesson is built in**: the action-consistency check requires an explicitly declared action semantics (`action_semantics`). The library and CLI default `absolute-teleop` corresponds only to one verified caliber (AgiBot teleoperation recordings, where action and state are same-source and bit-identical). **Before switching datasets, re-verify the action semantics** — running a consistency check on same-source recorded fields without verifying semantics is a tautology, not a valid check (lesson from the real-data run of 2026-11-29: a check with undeclared semantics only yields a false 0-error reassurance).

## Measured Results (clean baseline, archived caliber of 2026-11-29)

AgiBot World Alpha (cadene/agibot_alpha_v30, 267 trajectories, 388,683 frames, 14 joints, 30Hz):

- Timestamp monotonicity / tick / value domain / NaN / format / action consistency: **0 hits**
- Dedup gate: **202 frames** fully duplicated
- Field-completeness gate: **50,117 frames** (12.9%, natively missing skill/task text)

> Caliber note: this module's field-completeness gate uses the **union caliber** (frames missing either skill or task text — 50,117 frames); the method paper and the 2026-11-29 archive use a **per-field sum caliber** for the five-gate "field completeness" figure (100,234 frames, 25.8%). Both calibers describe the same batch of native missing fields; align the caliber when recomputing.

Reverse-path interception (experimental caliber of 2026-12-06, gross/net dual calibers side by side):
For the seven single-sided defect classes (D1–D7), **gross detection was 100%** (chained injection removes collision artifacts; the archived experiment showed 92.6%–100%, with sub-100 figures caused by collisions of unsorted injections, not misses). **D8 action–state synchronized forgery (in-domain +0.2 rad) had net detection of 0** (gross detection 12.98%–13.08%, attributed entirely to random overlap between natively field-missing frames and injected frames; native_overlap is listed item by item) — an empirically demonstrated design boundary: physical checks only vouch for intra-file quality; anti-forgery relies on the source anchor, and no absolute anti-fake claim is made.

**v0.3 cross-source narrowing evidence** (real AgiBot World Alpha, 388,683 frames, rates 0.05/0.10/0.20):
D8 partial-synchronization forgery (independent columns modified while the combined-vector copies were not synced) had **gross cross-source detection of 100%** (net 86.88%–86.98%; the difference is random overlap between the clean baseline and injected frames). D8+ full-copy synchronized forgery (all redundant copies changed consistently) had **net detection of 0%** (gross 12.96%–13.06%, attributed entirely to native field-missing frame overlap). Coverage boundaries are honestly labeled: cross-source narrowing catches forgeries that "miss a copy"; fully consistent forgery across all copies remains invisible, and no absolute anti-fake claim is made.

## CI Integration (v0.4)

- **This repo's pipeline**: `.github/workflows/ci.yml` — Python 3.10/3.11/3.12 matrix, installing dependencies and running the full synthetic unit tests. Real data never enters the repo; smoke tests with `HENGZHEN_REAL_DATA` run locally.
- **Reusable dataset health-check workflow**: `.github/workflows/reusable-hengzhen-check.yml` (`workflow_call`) — any dataset repository can reference it to bring verification into its pipeline: auto format detection (detect provenance) → four checks, five gates, cross-source health check and grading (exit code 1 on any check hit, turning the pipeline red) → GB/Z 218.1 clause report → report artifact archived. See `examples/caller-check.yml` for a calling example.
- Caliber reminder: `action_semantics` must be re-verified per dataset; the default corresponds only to the AgiBot teleoperation same-source recording caliber and is not a free pass.

## Boundary Calibers

- Physical checks verify only intra-file quality; **authenticity rests on trust in the source** — provenance is recorded for audit, not absolute anti-fake.
- Synchronized forgery (D8) is invisible from a single source; cross-source redundancy partially narrows it (a missed copy gets caught), while fully consistent forgery across all copies remains invisible — coverage is honestly labeled.
- "Recomputable" means results carry caliber triples available for audit and recomputation; full third-party reproduction depends on how open the toolchain is.

## Tests

```bash
python -m unittest discover -s tests            # synthetic-data unit tests (adapters included)
HENGZHEN_REAL_DATA=<agibot_sample dir> python -m unittest tests.test_real_smoke  # real-data smoke
```

v0.2 adapter smoke (2026-12-06): on a real AgiBot World Alpha sample, the LeRobot adapter auto-detected v3.0 and normalized it; the clean baseline reproduced item by item (dedup 202, field completeness 50,117, all others 0), equivalent item by item to the canonical loader.

v0.3 smoke (2026-12-06): both cross-source mappings passed sampled verification and were declared; the clean run had zero cross-source check hits; the full suite of 38 unit tests (real data included) all green.

<!-- PORTAL:START (auto portal links, do not remove) -->

---

<p align="center">🧩 <a href="https://www.modelscope.cn/profile/zongyuanroot">ModelScope Works Page</a></p>
<!-- PORTAL:END -->
