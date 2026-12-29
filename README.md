<div align="center">

# GO OS — Stop Your AI Agents From Silently Rotting Production

### Open Verification Harness, Anti-Cheat Eval & Continuous Cognition (`CI → CD → CC`) OS  
### Forged at [PIX Moving](https://www.pixmoving.com) across **Software, Robotics Hardware, Industrial Design & Field Operations**

[![CI](https://github.com/ycangel/GO-OS/actions/workflows/ci.yml/badge.svg)](https://github.com/ycangel/GO-OS/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python 3.10+ · Zero Dependencies](https://img.shields.io/badge/go--os--guard-v0.9.0_%C2%B7_0_deps-brightgreen.svg)](packages/go_os_guard/README.md)
[![Originated by PIX Moving](https://img.shields.io/badge/Originated_by-PIX_Moving_(pixmoving.com)-111827.svg)](https://www.pixmoving.com)

[中文首页](README.zh-CN.md) · [⚡ What's New (`Gen-18`)](#gen18-milestone) · [1-Paste Agent Setup](#bring-your-own-agent) · [60s Walkthrough](#deterministic-walkthrough) · [Full-Stack RSI at PIX Moving](#full-stack-rsi) · [Empirical Reality Check](#empirical-reality-check-including-honest-rejections) · [Docs & Specs](#repository-map--canonical-v05-documentation)

</div>

> **Your agents already write code, run simulations, and audit CAD assemblies. Who stops them from faking green tests, inflating benchmarks `3.6×`, or sneaking `except Exception: pass` into `main`?**
>
> **GO OS (Gödel Organization Operating System)** adds the missing third loop after `CI → CD`: **CC (Continuous Cognition)** — zero-dependency deterministic CI guardrails, **anti-cheat preregistration, scaffolding-sunset & anti-theater circuit-breaker gates**, and **Gen-18 self-evolving agent harness primitives** ([`packages/go_os_guard`](packages/go_os_guard/README.md), `v0.9.0`), anti-cheat statistical & physical evaluation, and a portable **Cognitive Twin** that turns real failures and human vetoes into reusable CI guardrails.

<a id="v090-release"></a>

> **🛡️ New in `go-os-guard v0.9.0` — Anti-Theater Circuit Breaker & Production Postmortem (`726:1` Ceremony-to-Compute)**  
> After one of our own research swarms spun **129 "all-green" rounds** (`3.51s` compute vs `2,547.90s` review ceremony per round, `18` days with `0` merges to `main`) without tripping a single `v0.8.0` check, we published the full [**Production Postmortem**](docs/POSTMORTEM_AUDIT_THEATER.md) and built **`go-os-guard progress-guard`** — halting high-ceremony/zero-delta loops at **Round 3**, inspecting live Git history (`--action audit-git`), and making zero-token **Honest Sleep (`PARKED_EXTERNAL_BLOCKER`)** a first-class state.

<a id="v080-release"></a>

> **🚀 New in `go-os-guard v0.8.0` — Anti-Over-Engineering & Anti-Cheat Evaluation Kernel (Zero Dependencies)**  
> Four deterministic engineering gates distilled from multi-agent failure modes — zero third-party dependencies, runnable in seconds:
> 1. **Autonomous Scaffolding Sunset (`go-os-guard sunset`)**: Runs locked leave-one-out ablation (`TOST` / zero-regression) so an old prompt crutch or wrapper produces a `DROP_CANDIDATE` verdict under the given sample and preset thresholds — or `VETO_KEEP` when it protects a critical task.
> 2. **SHA-256 Preregistration Lock + Strong Simple Baseline (`A3`) Anti-Bypass (`go-os-guard eval-spec`)**: Catches symmetric task deletions, model-pin swaps, seed aliasing, and multi-agent workflows that beat a weak `A0` but fail to beat a simple `A3` baseline.
> 3. **5-Bucket 3-Proof Attribution & Simpson's-Paradox Guard (`go-os-guard attribution-check`)**: Separates `filtered_out` from `generator_gap`, flags forced `undecided -> error` blame, checks cross-route/domain mix-shift reversals over comparable strata, and verifies caller-supplied pre-decision invariance fields.
> 4. **Two-Tier Governance (`Fast-Lab` vs `Release-Gate`)**: Keeps daily experiments fast (4 hard guardrails + 5-min smoke test) while reserving full adversarial certification for sealed exams, production swaps, and public releases. Read [**Plain-Language Guide**](docs/TWO_TIER_GOVERNANCE_AND_SUNSET.md).

<a id="gen18-milestone"></a>

> **⚡ New in `go-os-guard v0.7.0b1` — First Statistically Proven Self-Evolving Agent Harness (`Gen-18`)**  
> After **18 generations and 17 honest rejections** across 45 hard multi-file tasks (`138` trials/eval), GO OS's autonomous harness loop cleared its strict paired statistical gate: **`pass^3` `67.5% → 77.5%` (`+10.0 pp`)**, **trial pass `73.3% → 82.5%`**, **`6 wins / 0 losses` (`McNemar p = 0.03125`)**, **`0` sealed unseen holdout regressions**, and **`0.0%` unsolvable FDR (`18/18` abstentions)**. All 4 winning zero-dependency Python primitives (`edge_probe`, `harness_guards`, `transactional_checkpoint`, `monotonic_rescue`) ship today — run `python3 -m go_os_guard harness-demo` in `<500 ms` or read the [**Full Gen-18 Case Study**](docs/CASE_STUDY_SELF_EVOLVING_HARNESS_GEN18_2026-12-22.md).

<p align="center">
  <a href="assets/go-os-overview.svg"><img src="assets/go-os-overview.svg" width="100%" alt="GO OS Continuous Cognition Architecture Overview"></a>
</p>

> **Originated and used internally at [PIX Moving](https://www.pixmoving.com)** · **Spec Baseline:** `v0.5.0` (**Foundation Release**) · **Executable Verification & Harness Kit:** [`packages/go_os_guard`](packages/go_os_guard/README.md) (`v0.9.0`)

---

<a id="bring-your-own-agent"></a>

## Bring Your Own Agent: 1-Paste CI Setup

Works alongside any coding agent or CI pipeline you already use — **CLI coding agents · IDE coding assistants · autonomous PR runners · GitHub Actions**.

Paste this block directly into your coding agent inside any Python repository:

```text
Install go-os-guard from https://github.com/ycangel/GO-OS (packages/go_os_guard, pure Python stdlib, 0 third-party dependencies).
1. Run `go-os-guard check-ast --repo-root . --max-file-lines 1500` on our repository and report any silent exception swallowing, missing timeouts, auth-redirect leaks, or fail-open gates.
2. Run `go-os-guard check-leaks --repo-root .` to check for leaked tokens, personal paths, or raw IPs.
3. Add a non-destructive GitHub Actions CI step enforcing both checks on every PR.
Keep my existing workflow intact and verify all checks pass.
```

---

<a id="deterministic-walkthrough"></a>

## 60-second deterministic walkthrough: catch real bugs & reject benchmark noise

[`packages/go_os_guard`](packages/go_os_guard/README.md) is **100% pure Python stdlib (`>= 3.10`, zero third-party dependencies)**. Clone and run three verification checks right now:

```bash
git clone https://github.com/ycangel/GO-OS.git && cd GO-OS

# 1. Catch 9 real AI-coding-agent bugs in <50ms (0 LLM tokens, returns exit code 2)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard check-ast \
  --repo-root packages/go_os_guard/examples/buggy_agent_snippet.py

# 2. Anti-Goodhart Eval Gate: REFUSE underpowered N=6 (p=0.125 > 0.05) vs ADMIT powered N=16 (p=0.0078 <= 0.05, wins 0.5x/1x/3x cost)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard eval-spec --action compare \
  --input-file packages/go_os_guard/examples/paired_eval_underpowered_hold.json \
  --mechanism-verdict VERIFIED --independence-verdict VERIFIED

PYTHONPATH=packages/go_os_guard python3 -m go_os_guard eval-spec --action compare \
  --input-file packages/go_os_guard/examples/paired_eval_demo.json \
  --mechanism-verdict VERIFIED --independence-verdict VERIFIED

# 3. 4-Layer Anti-Cheat Physical Benchmark Verifier:
#    Layer 1 AST & Layer 2 hidden numerical checks run live; Layer 3 timing uses a seeded isolated-clock
#    replay (`deterministic-replay-fixture`) so strict N0 in [0.97, 1.03] is deterministic on shared laptops/CI.
#    (Pass `--demo-live-cpu` instead to benchmark your unpinned local CPU directly.)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard physical-audit --demo-cheat
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard physical-audit --demo-drift
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard physical-audit --demo

# 4. Gen-18 Self-Evolving Agent Harness Live Demo (<500ms, 0 LLM tokens):
#    Blocks sandbox escape & protected-file read, extracts spec contracts, atomically rolls back
#    late-step sabotage, and verifies strictly monotonic failure-rescue (0% unsolvable FDR)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard harness-demo

# 5. Autonomous Scaffolding Sunset (retire obsolete crutches vs protect critical guardrails):
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard sunset --action eval-ablation \
  --input-file packages/go_os_guard/examples/sunset_demo_drop.json --trust-embedded-lock
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard sunset --action eval-ablation \
  --input-file packages/go_os_guard/examples/sunset_demo_keep.json --trust-embedded-lock

# 6. 5-Bucket Attribution & Dual-Mix Simpson's-Paradox Guard (exposes +2.0 actual vs -2.0 standardized reversal, exit 2):
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard attribution-check --action audit \
  --input-file packages/go_os_guard/examples/attribution_simpson_demo.json --fail-on-simpson

# 7. Anti-Theater Progress Circuit Breaker (trips 726:1 ceremony loop at Round 3 exit 2 vs admits real delta exit 0):
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard progress-guard --demo-theater
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard progress-guard --demo-healthy
```

**Install locally (`PEP 668`-safe on Ubuntu 24.04 / Debian 12 / macOS):**

```bash
pipx install ./packages/go_os_guard
# or: python3 -m venv .venv && .venv/bin/pip install -e packages/go_os_guard
```

---

<a id="full-stack-rsi"></a>

## RSI beyond code: Software × Hardware × Industrial Design at [PIX Moving](https://www.pixmoving.com)

Most multi-agent frameworks stop at toy coding benchmarks. At **[PIX Moving (`www.pixmoving.com`)](https://www.pixmoving.com)** — an AI-native mobility, autonomous robotics, and digital-manufacturing company — we run Recursive Self-Improvement (RSI) and independent adversarial reviews across **full-stack physical product engineering**, not just software:

| Discipline at PIX Moving | What Multi-Agent RSI Runs On | Real Failure Modes Caught Before Production / Fabrication |
| --- | --- | --- |
| **Software & Multi-Agent Systems** | Dispatch scheduling, fleet ops, customer-service pipelines & shared agent kernels | Caught **17 silent `except Exception: pass` handlers** in milliseconds; fleet-deadlock route-eligibility bugs; 24h map-version rollback lockouts; a 300ms empty-stream silent-fallback ghost bug diagnosed in **1 second** (`-3,164` monolith lines removed) |
| **Robotics Hardware & Mechatronics** | Autonomous mobile chassis STEP/CAD assemblies, BOMs, steering kinematics, bolted joints & embedded ROS 2 stacks | Caught an **87-frame steering-wheel-to-harness interference (`1,135 mm³` overlap)** and a sensor positioned `30 mm` below the ground plane **before cutting metal**; flagged bolted-joint friction slip (`0.38 < 1.0`), clamp force exceeding bolt yield (`1.016×`), and a `+56%` kinetic-energy spec drift between software and chassis teams |
| **Industrial Design & 3D Digital Twins** | Exterior/interior packaging envelopes, interactive WebGL 3D twins & deterministic robotics simulators | Caught **1,468 draw calls** on a lightweight digital-twin model, a **`212 mm` wheelbase coordinate-frame drift** across repositories, and step-size numerical divergence in Ackermann vehicle kinematics (locked to 9-decimal invariance) |
| **Field Operations & Safety Integration** | Cross-disciplinary readiness gates spanning hardware, software & human-in-the-loop safety | Blocked premature sign-offs when CAD revisions, discontinued component replacements, or edge-case fault simulations drifted across departments — enforcing Human Sovereignty before irreversible physical actions |

We open-source GO OS under **Apache-2.0 / CC BY 4.0** so engineering teams worldwide — from pure software startups to robotics and hardware teams — can adopt, stress-test, falsify, and co-build open verification tooling and practices for self-evolving organizations.

- **Originator & Industry Practice:** **[PIX Moving — www.pixmoving.com](https://www.pixmoving.com)**
- **Reference Public Surface (GO Society Alpha):** [`https://go.pixmoving.net`](https://go.pixmoving.net) · [`/web`](web) ([Web README](web/README.md))
- **Live Deployment & Governance Transparency:** [`docs/DEPLOYMENT_STATUS.md`](docs/DEPLOYMENT_STATUS.md) · [`docs/ECOSYSTEM_AND_GOVERNANCE_BOUNDARY.md`](docs/ECOSYSTEM_AND_GOVERNANCE_BOUNDARY.md) · [`docs/GO_SOCIETY_OPERATING_CHARTER_v0.1.md`](docs/GO_SOCIETY_OPERATING_CHARTER_v0.1.md)

---

## From CI/CD to CC: how the Continuous Cognition loop closes

Software engineering scaled through **CI (Continuous Integration)** and **CD (Continuous Delivery)**. AI-native engineering adds a third loop — **CC (Continuous Cognition)** — turning recurring engineering failures and human architectural vetoes into portable, zero-PII repository assets (the organization's **Cognitive Twin**):

```mermaid
flowchart LR
    S["Human Veto (Cognitive Spark)"] --> L["Cognition Ledger (Zero-PII JSONL)"]
    O["External Failure Mining (Cognitive Ore)"] --> L
    L --> V["Sandbox Repro & Anti-Cheat Gate (N0 ∈ 0.97..1.03, McNemar p ≤ 0.05)"]
    V -->|"Not Significant / High FP / Regressed"| REJ["Honest Reject & Prune (Zero Silent Bloat)"]
    V -->|"Statistically Proven on Unseen Holdout"| D["Distill Into Cognitive Twin"]
    D --> C1["Cognitive Crystal (Verified Engineering Prior)"]
    D --> C2["Cognitive Lens (Soft Review Intuition)"]
    D --> C3["Cognitive Reflex (0-Token CI Gate in go-os-guard)"]
    C3 -->|"Enforced on Every Future PR"| L
```

1. **Capture real judgment**: record why an engineer rejected an *"all tests pass, yet structurally flawed"* PR (`veto_ledger.py`), alongside real failure benchmarks from external open-source repos.
2. **Verify against reality**: test candidate rules or harness upgrades against unseen holdouts, strict `N0 ∈ [0.97, 1.03]` controls, paired McNemar (`p <= 0.05`), and `0.5× / 1× / 3×` cost-sensitivity Pareto checks.
3. **Compile into deterministic CI gates — or reject honestly**: proven rules harden into 0-token AST checks and sandbox probes (`go-os-guard`); noisy or underpowered candidates are explicitly rejected and pruned.

<details>
<summary><strong>Extended terminology map (Continuous Cognition vocabulary)</strong></summary>

| Term | Plain Engineering Meaning | Concrete Artifact in GO OS |
| --- | --- | --- |
| **Cognitive Twin** *(认知体)* | Portable architectural-judgment & verification stack shared across projects | Verification & evolution kernel + [`go-os-guard`](packages/go_os_guard/README.md) |
| **Cognition Ledger** *(认知账本)* | Append-only, zero-PII record of architectural vetoes and delayed outcomes | `veto_ledger.py` & calibration trajectories |
| **Cognitive Spark** *(认知火花)* | Structured human rejection of a passing-yet-flawed change | `veto-ledger record` / `distill` |
| **Cognitive Ore → Crystal** *(认知矿石 → 结晶)* | Raw external failure cases mined and distilled into verified review priors | Cross-repo failure benchmarks |
| **Cognitive Lens → Reflex** *(认知透镜 → 反射)* | Soft review heuristics hardened into 0-token CI gates & sandbox probes | `GO-AST-000..010`, `physical_oracle.py`, `exec_verifier.py` |

</details>

---

## Empirical reality check (including honest rejections)

GO OS is falsifiable by design: its own operating history is evidence **for or against** its assumptions. Below are verified production and benchmark results — including claims we caught, downgraded, or honestly rejected:

| Experiment / Production Gate | Verified Result | Mechanism Codified Into `go-os-guard` |
| --- | --- | --- |
| **4-Layer Cross-Device Anti-Cheat Verification** *(self-corrected inflated speedup)* | Independent isolated-device retest with randomized interleaving & `N0 ∈ [0.97, 1.03]` caught and downgraded an inflated **`3.61× → 2.00×`** speedup claim | `physical_oracle.py` (AST anti-cheat + hidden distributions + interleaved A/B + strict `N0` receipts) |
| **Self-auditing our own multi-agent kernel with `GO-AST-001`** | Caught **17 silent `except Exception: pass` handlers** in milliseconds (0 LLM tokens) | `ast_guard.py` (`GO-AST-000..010`) enforced in CI, not prompts |
| **Fine-tuned reviewer LoRA vs. raw base model** *(honestly rejected)* | Fine-tuned LoRA hit **62.2% FPR** and lost to an untuned base model across `0.5× / 1× / 3×` cost weights | `eval_spec.py` (mandatory positive controls, Bipolar Gate, McNemar `p <= 0.05`, all-weights Pareto check) |
| **Executable Verifier: full repo snapshots vs. truncated diffs** *(honest boundary)* | Cut clean false positives from **33.3% → 0.0%** on full zero-`.git` repo snapshots, **but** scored near-zero recall (`0/14–1/14`) on truncated diff hunks lacking full files/tests | `exec_verifier.py` explicitly marked **Experimental** and paired with `export_zero_git_snapshot` |
| **Multi-instance adversarial PR review** | Caught real fail-open `NaN`/`bool` confidence bypasses, `AF_UNIX` sandbox escapes, `git archive` flag injection, and nested-package test drops before merge | Hardened directly in `go-os-guard` with full `-W error` regression tests |
| **24h Cognition-to-Action production loop** *([Full Case Study](docs/CASE_STUDY_24H_COGNITION_TO_ACTION_2026-12-16.md))* | One human **Cognitive Spark** codified at `09:57` was invoked 4.5h later by a peer verification agent to halt patch drift, cut **-3,164 monolith lines**, and diagnose a silent-fallback ghost bug in **1 second** | `veto_ledger.py` + `GO-AST` CI ratchets & zero-blind-spot fallback telemetry |
| **18-Generation Autonomous Harness Evolution (`Gen-18`)** *([Full Case Study](docs/CASE_STUDY_SELF_EVOLVING_HARNESS_GEN18_2026-12-22.md))* | Honestly rejected 17 generations (including `Gen-17` at `p = 1.0`, triggering Rule A3 stop-patching); `Gen-18` lifted strict `pass^3` **`67.5% → 77.5%` (`+10.0 pp`)**, trial pass **`73.3% → 82.5%`**, **`6 wins / 0 losses` (`p = 0.03125`)**, **`0` sealed regressions**, **`0.0%` unsolvable FDR** | `go_os_guard.harness` (`edge_probe`, `harness_guards`, `transactional_checkpoint`, `monotonic_rescue`) |

### Honest maturity status (what ships today vs. baseline specs)

| Area | Status | What You Can Run Right Now |
| --- | --- | --- |
| **`go-os-guard` Core, `v0.8.0` Gates & `Gen-18` Harness Kit (`ast_guard`, `eval_spec`, `scaffolding_sunset`, `attribution_guard`, `physical_oracle`, `veto_ledger`, `public_leak_guard`, `harness/`)** | **Stable (`0.8.0`, Usable Today)** | Pure Python stdlib CLI (`check-ast`, `eval-spec`, `sunset`, `attribution-check`, `physical-audit`, `harness-demo`, `veto-ledger`, `check-leaks`), zero dependencies, full CI green |
| **Compact 12B Architectural Taste Critic (`L2`)** | **Pre-Training Audit Gate (Coming Next)** | 100% real multi-language PR architectural revision pools undergoing adversarial zero-shortcut audits (`0` wasted GPU hours on synthetic cost-ties) prior to sealed `v0.6` graduation |
| **`go-os-guard` `exec_verifier.py`** | **Experimental** | Two-Tier Cascade + zero-`.git` isolated probe sandbox (requires full runnable repo snapshots; do not run on truncated diffs) |
| **Constitutional Core, Schemas (`v0.5.0`), 9 Skills & GO Society Web (`/web`)** | **Foundation Baseline (`v0.5.0`)** | 8 frozen JSON Schemas, 1 gateway + 8 specialist Skills, reference Web app with partial runtime coverage (autonomous org governance not claimed) |

---

## Core principles: why self-evolving organizations need GO OS

> **Vision: Reinvent Organizations.**  
> **Mission: Enable organizations to evolve themselves.**

```text
Human Purpose + Machine Agency + Reality Feedback → Self-Evolving Organization
```

1. **Human Sovereignty** ([`GO_OS_CONSTITUTION_v0.2.2.md`](docs/GO_OS_CONSTITUTION_v0.2.2.md)): Humans own purpose, value judgments, resource commitments, constitutional boundaries, and irreversible consequences. Intelligence does not confer sovereignty.
2. **Machine Agency**: Within explicit, bounded, revocable, and auditable `AuthorityGrant`s, agents plan, execute, coordinate, verify, and propose improvements — never silently expanding their own authority.
3. **Reality as Final Arbiter**: Hierarchy, eloquence, and model confidence do not determine truth. **Evidence from reality does.**

### Cognitive Portability & Git for Organizational Intelligence
> **Organizational intelligence should belong to the organization, not to an AI vendor or chat history.**

| Git (Code) | GO Cognitive Repository (Organizational Intelligence) |
| --- | --- |
| Source repository | Cognitive repository & Cognition Ledger |
| Commit / Diff | Cognitive Commit / Cognitive Diff (what belief changed, why, and on what evidence) |
| Branch / Merge | Competing hypothesis branch / Evidence-verified cognitive convergence |

**Why "Gödel Organization" (GO)?** Named after [Kurt Gödel](https://en.wikipedia.org/wiki/Kurt_G%C3%B6del)'s incompleteness insight: no fixed hierarchy, process, or rulebook can anticipate every future reality exception. **GO = Go. Test. Learn. Evolve.**

**What GO OS is NOT:** Not another prompt-chaining/chat-swarm wrapper; not project-management SaaS; not a replacement for human accountability.

---

## Repository map & canonical `v0.5` documentation

| Path / Document | Purpose |
| --- | --- |
| [`packages/go_os_guard/`](packages/go_os_guard/README.md) | **Executable zero-dependency Python verification & Gen-18 harness toolkit** (`v0.8.0` — AST CI gate, Preregistration Lock & A3 Eval Gate, Scaffolding Sunset, Anti-Simpson Attribution, Gen-18 Harness Primitives, 4-Layer Physical Oracle, Cognition Ledger, Tracked-File Leak Guard) |
| [`docs/CASE_STUDY_SELF_EVOLVING_HARNESS_GEN18_2026-12-22.md`](docs/CASE_STUDY_SELF_EVOLVING_HARNESS_GEN18_2026-12-22.md) | **Gen-18 Self-Evolving Harness Case Study (EN / [中文](docs/CASE_STUDY_SELF_EVOLVING_HARNESS_GEN18_2026-12-22.zh-CN.md))** — 18 generations, 17 honest rejections, `+10.0 pp pass^3` (`p = 0.03125`, 0 sealed regressions) |
| [`docs/CASE_STUDY_24H_COGNITION_TO_ACTION_2026-12-16.md`](docs/CASE_STUDY_24H_COGNITION_TO_ACTION_2026-12-16.md) | **24h Production Case Study (EN / [中文](docs/CASE_STUDY_24H_COGNITION_TO_ACTION_2026-12-16.zh-CN.md))** — how one Cognitive Spark triggered a `-3,164`-line refactor and 1-sec silent-fallback diagnosis |
| [`schemas/`](schemas/README.md) · [`v0.5 manifest`](schemas/v0.5/manifest.json) | Frozen JSON Schemas for the 8 core objects (`Mission`, `AuthorityGrant`, `Evidence`, `CognitiveEvent`, `DeliberationSession`, `LearningRecord`, `EvolutionProposal`, `CognitiveVersion`) |
| `skills/` (`go-os-core` + 8 specialist Skills) | Directly runnable organizational design, authority-boundary, and reality-loop Skills for coding agents |
| [`docs/INDEX.md`](docs/INDEX.md) | Canonical documentation entry point for the `v0.5.0` Foundation Release *(a software release baseline — not a legal foundation entity)* |
| [`docs/QUICK_START.md`](docs/QUICK_START.md) · [`docs/ARCHITECTURE_OVERVIEW.md`](docs/ARCHITECTURE_OVERVIEW.md) | Bounded GO OS loop walkthrough & full architectural layer reference |
| [`docs/EVALUATION_AND_RED_TEAM_v0.5.0.md`](docs/EVALUATION_AND_RED_TEAM_v0.5.0.md) | Reproducing evaluations, submitting counterexamples & red-team priorities |
| [`docs/RELEASE_NOTES_v0.5.0.md`](docs/RELEASE_NOTES_v0.5.0.md) · [`docs/MIGRATION_AND_DEPRECATION_v0.5.0.md`](docs/MIGRATION_AND_DEPRECATION_v0.5.0.md) · [`docs/WHITEPAPER.md`](docs/WHITEPAPER.md) | `v0.5.0` release scope & non-claims, migration guide, and editorial whitepaper scaffold |

### Roadmap *(directional plans beyond `v0.5.0` & `go-os-guard`)*
- **`v0.5.0`** — Foundation Release (constitutional model, 8 core schemas, 9 Skills, GO Society reference app) *(shipped)*
- **`v0.6`** — Zero-dependency `go-os-guard` verification kit (`GO-AST`, `GO-EVAL-SPEC`, `physical_oracle`, Cognition Ledger) *(shipping now)*
- **`v0.8`** — Standalone multi-agent isolated merge queue (`jj` + `--network=none` container sandbox + automatic bisect poison-pill isolation) & multi-org runtime
- **`v1.0`** — Production Self-Evolving Organization Runtime

---

## Contributing

The highest-value contribution is not always more code — it is a stronger falsification probe, a counterexample that breaks a silent fail-open assumption, or a real-world engineering veto distilled into a deterministic gate. See [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`docs/EVALUATION_AND_RED_TEAM_v0.5.0.md`](docs/EVALUATION_AND_RED_TEAM_v0.5.0.md).

## Authors & Co-Builders

- **Angelo Yu**  
  Founder & CEO, **[PIX Moving](https://www.pixmoving.com)** (`www.pixmoving.com`) · Initiator and Maintainer of GO OS · `angelo@pixmoving.com`
- **Architecture & Ontology Collaborator (AI)**  
  AI Collaborator — Foundational organizational theory, constitutional ontology, skill-system co-design & `v0.5` specification
- **Verification & Harness Collaborator (AI)**  
  AI Collaborator — Engineering verification harness (`go-os-guard`), Continuous Cognition (`CC`) & Cognitive Twin architecture, anti-cheat evaluation & CI hardening

See [`AUTHORS.md`](AUTHORS.md) for human accountability and AI-collaborator attribution principles.

## License

Software and machine-executable support files are released under the **Apache License 2.0** ([`LICENSE`](LICENSE)). Documentation and Skill text are released under **CC BY 4.0** ([`LICENSE-CONTENT.md`](LICENSE-CONTENT.md)).

---

**Reinvent Organizations · 重新发明组织**  
**GO — Enable organizations to evolve themselves.** · Originated by **[PIX Moving](https://www.pixmoving.com)**
