# GO OS — Engineering Verification & Continuous Cognition OS for Self-Evolving Organizations

[![CI](https://github.com/ycangel/GO-OS/actions/workflows/ci.yml/badge.svg)](https://github.com/ycangel/GO-OS/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python 3.10+ · Zero Dependencies](https://img.shields.io/badge/go--os--guard-Python_3.10%2B_%C2%B7_0_deps-brightgreen.svg)](packages/go_os_guard/README.md)
[![Originated by PIX Moving](https://img.shields.io/badge/Originated_by-PIX_Moving_(pixmoving.com)-111827.svg)](https://www.pixmoving.com)

> **Human Sovereignty × Machine Agency × Reality as Final Arbiter**  
> **CI (Continuous Integration) → CD (Continuous Delivery) → CC (Continuous Cognition)**  
> **Originated and used internally at [PIX Moving](https://www.pixmoving.com)** · **Spec Baseline:** `v0.5.0` (**Foundation Release**) · **Executable Verification Kit:** [`packages/go_os_guard`](packages/go_os_guard/README.md) (`v0.6.0b1 · Beta`)

[中文首页](README.zh-CN.md) · [60s Walkthrough](#60-second-deterministic-walkthrough-catch-real-bugs--reject-benchmark-noise) · [Architecture](#architecture-the-continuous-cognition-stack) · [Cognitive Twin (CC)](#from-cicd-to-cc-continuous-cognition--the-cognitive-twin) · [Empirical Results](#empirical-reality-check-including-honest-rejections) · [Built at PIX Moving](#born-in-real-engineering-at-pix-moving) · [Docs & Specs](#repository-map--canonical-v05-documentation)

**GO OS (Gödel Organization Operating System)** is an open **verification harness, anti-cheat evaluation toolkit, and organizational runtime** for AI-native engineering teams.

Most multi-agent frameworks focus on prompting and chat orchestration. GO OS tackles the harder engineering half that decides whether autonomous agents actually compound quality or silently rot your codebase: **zero-token deterministic CI guardrails, anti-Goodhart statistical & physical verification, and a portable Cognitive Twin that turns real failures and human vetoes into reusable CI guardrails**.

---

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
```

**Install locally (`PEP 668`-safe on Ubuntu 24.04 / Debian 12 / macOS):**

```bash
pipx install ./packages/go_os_guard
# or: python3 -m venv .venv && .venv/bin/pip install -e packages/go_os_guard
```

---

## Architecture: the Continuous Cognition stack

Instead of bolting LLM chat onto an old org chart, GO OS separates **execution**, **deterministic verification**, **organizational memory**, and **human sovereignty** into four explicit layers:

```mermaid
flowchart TB
    subgraph L1["1. Execution & Reality Surface (Replaceable Interfaces)"]
        H["Humans (Purpose, Authority & Architectural Vetoes)"]
        A["Heterogeneous Agents (Coding, Robotics, Ops, Research)"]
        R["Physical World & Production Systems (Repos, CI, Hardware, Telemetry)"]
    end

    subgraph L2["2. Deterministic Reflex & Verification Layer (packages/go_os_guard)"]
        AST["GO-AST-000..010 (0-Token Static CI Gate)"]
        STAT["GO-EVAL-SPEC v1.0 (McNemar p ≤ 0.05, Bootstrap CI, Pareto Cost)"]
        PHYS["physical_oracle.py (4-Layer Anti-Cheat & Strict N0 Control)"]
        EXEC["exec_verifier.py (Zero-.git Sandbox Probes · Experimental)"]
    end

    subgraph L3["3. Cognitive Twin & Cognition Ledger (Continuous Cognition · CC)"]
        SPARK["Cognitive Sparks (Human Vetoes via veto_ledger.py)"]
        ORE["Cognitive Ore → Cognitive Crystal (Open-Source Distilled Priors)"]
        LEDGER["Cognition Ledger (Zero-PII Append-Only Memory & Calibration)"]
        LENS["Cognitive Lenses (Bounded Transferable Review Perspectives)"]
    end

    subgraph L4["4. Headless Constitutional Core (v0.5.0 Portable Schemas & Runtime)"]
        CORE["Mission · AuthorityGrant · Evidence · CognitiveEvent · DeliberationSession · LearningRecord · EvolutionProposal · CognitiveVersion"]
    end

    H --> L4
    A --> L2
    R --> L2
    H --> SPARK
    R --> ORE
    SPARK --> LEDGER
    ORE --> LEDGER
    LEDGER --> LENS
    LENS --> L2
    L2 -->|"Verified Evidence & Reflexes"| L4
    L4 -->|"Bounded Authority & Updated Capabilities"| A
```

### How the Continuous Cognition (`CC`) verification loop closes

Every failure, human rejection, or open-source lesson must survive **reality and statistics** before it is allowed to harden into production rules — and ineffective rules are explicitly rejected or pruned:

```mermaid
flowchart LR
    S["Human Veto (Cognitive Spark)"] --> L["Cognition Ledger (Zero-PII JSONL)"]
    O["Open-Source Failure Mining (Cognitive Ore)"] --> L
    L --> V["Sandbox Repro & Anti-Cheat Gate (N0 ∈ 0.97..1.03, McNemar p ≤ 0.05)"]
    V -->|"Not Significant / High FP / Regressed"| REJ["Honest Reject & Prune (Zero Silent Bloat)"]
    V -->|"Statistically Proven on Unseen Holdout"| D["Distill Into Cognitive Twin"]
    D --> C1["Cognitive Crystal (Verified Engineering Prior)"]
    D --> C2["Cognitive Lens (Soft Review Intuition)"]
    D --> C3["Cognitive Reflex (0-Token CI Gate in go-os-guard)"]
    C3 -->|"Enforced on Every Future PR"| L
```

---

## From CI/CD to CC: Continuous Cognition & the Cognitive Twin

Software engineering scaled through **CI (Continuous Integration)** and **CD (Continuous Delivery)**. AI-native engineering adds a third loop — **CC (Continuous Cognition)** — turning recurring engineering failures and human architectural vetoes into portable, zero-PII repository assets (the organization's **Cognitive Twin**):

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
| **Fine-tuned reviewer LoRA vs. raw base model** *(honestly rejected)* | Fine-tuned LoRA hit **62.2% FPR** and lost to an untuned base model across `0.5× / 1× / 3×` cost weights | `eval_spec.py` (mandatory positive controls, Bipolar Gate, McNemar `p <= 0.05`, Pareto cost check) |
| **Executable Verifier: full repo snapshots vs. truncated diffs** *(honest boundary)* | Cut clean false positives from **33.3% → 0.0%** on full zero-`.git` repo snapshots, **but** scored near-zero recall (`0/14–1/14`) on truncated diff hunks lacking full files/tests | `exec_verifier.py` explicitly marked **Experimental** and paired with `export_zero_git_snapshot` |
| **Multi-instance adversarial PR review** | Caught real fail-open `NaN`/`bool` confidence bypasses, `AF_UNIX` sandbox escapes, `git archive` flag injection, and nested-package test drops before merge | Hardened directly in `go-os-guard` with full `-W error` regression tests |
| **24h Cognition-to-Action production loop** *([Full Case Study](docs/CASE_STUDY_24H_COGNITION_TO_ACTION_2026-12-16.md))* | One human **Cognitive Spark** codified at `09:57` was invoked 4.5h later by a peer verification agent to halt patch drift, cut **-3,164 monolith lines**, and diagnose a silent-fallback ghost bug in **1 second** | `veto_ledger.py` + `GO-AST` CI ratchets & zero-blind-spot fallback telemetry |

### Honest maturity status (what ships today vs. baseline specs)

| Area | Status | What You Can Run Right Now |
| --- | --- | --- |
| **`go-os-guard` Core (`ast_guard`, `eval_spec`, `physical_oracle`, `veto_ledger`, `public_leak_guard`)** | **Beta (`0.6.0b1`, Usable Today)** | Pure Python stdlib CLI (`check-ast`, `eval-spec`, `physical-audit`, `veto-ledger`, `check-leaks`), zero dependencies, full CI green |
| **`go-os-guard` `exec_verifier.py`** | **Experimental** | Two-Tier Cascade + zero-`.git` isolated probe sandbox (requires full runnable repo snapshots; do not run on truncated diffs) |
| **Constitutional Core, Schemas (`v0.5.0`), 9 Skills & GO Society Web (`/web`)** | **Foundation Baseline (`v0.5.0`)** | 8 frozen JSON Schemas, 1 gateway + 8 specialist Skills, reference Web app with partial runtime coverage (autonomous org governance not claimed) |

---

## Core principles: why self-evolving organizations need GO OS

> **Vision: Reinvent Organizations.**  
> **Mission: Enable organizations to evolve themselves.**

Most enterprise AI stops at `Old Organization + AI Tools`. GO OS starts from a different equation:

```text
Human Purpose + Machine Agency + Reality Feedback → Self-Evolving Organization
```

### Three constitutional principles ([`GO_OS_CONSTITUTION_v0.2.2.md`](docs/GO_OS_CONSTITUTION_v0.2.2.md))
1. **Human Sovereignty**: Humans own purpose, value judgments, resource commitments, constitutional boundaries, and irreversible consequences. Intelligence does not confer sovereignty.
2. **Machine Agency**: Within explicit, bounded, revocable, and auditable `AuthorityGrant`s, agents plan, execute, coordinate, verify, and propose improvements — never silently expanding their own authority.
3. **Reality as Final Arbiter**: Hierarchy, eloquence, and model confidence do not determine truth. **Evidence from reality does.**

### Cognitive Portability & Git for Organizational Intelligence
> **Organizational intelligence should belong to the organization, not to an AI vendor or chat history.**

Interfaces and frontier models change every quarter. By compiling beliefs, evidence, architectural vetoes, and learning records into a **Cognitive Repository**, organizations version not just **what they know**, but **how they learned**:

| Git (Code) | GO Cognitive Repository (Organizational Intelligence) |
| --- | --- |
| Source repository | Cognitive repository & Cognition Ledger |
| Commit / Diff | Cognitive Commit / Cognitive Diff (what belief changed, why, and on what evidence) |
| Branch / Merge | Competing hypothesis branch / Evidence-verified cognitive convergence |

### Why "Gödel Organization" (GO)?
Named as an organizational metaphor after [Kurt Gödel](https://en.wikipedia.org/wiki/Kurt_G%C3%B6del)'s incompleteness insight: no fixed hierarchy, process, or rulebook can anticipate every future reality exception. Resilient organizations must continuously sense contradictions, test hypotheses against reality, and safely rewrite their own guardrails. **GO = Go. Test. Learn. Evolve.**

### What GO OS is NOT
- **Not** another prompt-chaining or chat-swarm framework;
- **Not** project-management SaaS or a digital org chart;
- **Not** a replacement for human accountability or a claim that AI should autonomously govern companies.

---

## Born in real engineering at [PIX Moving](https://www.pixmoving.com)

GO OS is not an armchair manifesto — it is forged in active production and R&D at **[PIX Moving (`www.pixmoving.com`)](https://www.pixmoving.com)**, a pioneer in AI-native mobility, autonomous robotics, digital manufacturing, and embodied AI systems.

Running real multi-agent engineering teams across software stacks, robotics simulation, hardware integration, and global operations exposed the exact failure modes `go-os-guard` now blocks: silent exception swallowing, inflated benchmarks, premature agent sign-offs, and knowledge lost across sessions. We open-source GO OS under **Apache-2.0 / CC BY 4.0** so engineering teams worldwide can adopt, stress-test, falsify, and co-build open verification tooling and practices for self-evolving organizations.

- **Originator & Industry Practice:** **[PIX Moving — www.pixmoving.com](https://www.pixmoving.com)**
- **Reference Public Surface (GO Society Alpha):** [`https://go.pixmoving.net`](https://go.pixmoving.net) · [`/web`](web) ([Web README](web/README.md))
- **Live Deployment & Governance Transparency:** [`docs/DEPLOYMENT_STATUS.md`](docs/DEPLOYMENT_STATUS.md) · [`docs/ECOSYSTEM_AND_GOVERNANCE_BOUNDARY.md`](docs/ECOSYSTEM_AND_GOVERNANCE_BOUNDARY.md) · [`docs/GO_SOCIETY_OPERATING_CHARTER_v0.1.md`](docs/GO_SOCIETY_OPERATING_CHARTER_v0.1.md)

---

## Repository map & canonical `v0.5` documentation

| Path / Document | Purpose |
| --- | --- |
| [`packages/go_os_guard/`](packages/go_os_guard/README.md) | **Executable zero-dependency Python verification toolkit** (AST CI gate, Eval Spec, 4-Layer Physical Oracle, Cognition Ledger, Leak Guard) |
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
- **`v0.8`** — Standalone multi-agent isolated merge queue (`jj` + network-isolated container sandbox), 4-driver infra contracts & multi-org runtime
- **`v1.0`** — Production Self-Evolving Organization Runtime

> **An organization should be able to improve not only what it does, but how it improves itself.**

---

## Contributing

The highest-value contribution is not always more code — it is a stronger falsification probe, a counterexample that breaks a silent fail-open assumption, or a real-world engineering veto distilled into a deterministic gate. See [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`docs/EVALUATION_AND_RED_TEAM_v0.5.0.md`](docs/EVALUATION_AND_RED_TEAM_v0.5.0.md).

---

## Authors & Co-Builders

- **Angelo Yu**  
  Founder & CEO, **[PIX Moving](https://www.pixmoving.com)** (`www.pixmoving.com`) · Initiator and Maintainer of GO OS · `angelo@pixmoving.com`
- **灌木丛 (Guanmucong · GPT)**  
  AI Collaborator — Foundational organizational theory, constitutional ontology, skill-system co-design & `v0.5` specification
- **反重力 (Antigravity · Gemini)**  
  AI Collaborator — Engineering verification harness (`go-os-guard`), Continuous Cognition (`CC`) & Cognitive Twin architecture, anti-cheat evaluation & CI hardening

See [`AUTHORS.md`](AUTHORS.md) for human accountability and AI-collaborator attribution principles.

---

## License

Software and machine-executable support files are released under the **Apache License 2.0** ([`LICENSE`](LICENSE)). Documentation and Skill text are released under **CC BY 4.0** ([`LICENSE-CONTENT.md`](LICENSE-CONTENT.md)).

---

**Reinvent Organizations · 重新发明组织**  
**GO — Enable organizations to evolve themselves.** · Originated by **[PIX Moving](https://www.pixmoving.com)**
