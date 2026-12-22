# Case Study: 18 Generations, 17 Honest Rejections, 1 Statistically Proven Breakthrough (`Gen-18`)

> **Date:** 2026-12-22 · **Release:** [`go-os-guard v0.7.0b1`](../packages/go_os_guard/README.md) (`go_os_guard.harness`)  
> **中文版:** [自进化 Agent Harness 实战实录（Gen-18）](CASE_STUDY_SELF_EVOLVING_HARNESS_GEN18_2026-12-22.zh-CN.md)

Most "self-improving agent" demos show a single cherry-picked prompt tweak and claim victory. Under strict falsification gates, **almost every clever harness patch fails** — either adding noise, overfitting development tasks, breaking unseen sealed tasks, or inflating false submissions on unsolvable tasks.

This case study records how GO OS's autonomous harness evolution loop ran **18 generations** against a hard 45-task multi-file coding benchmark (40 solvable multi-file systems tasks + 5 unsolvable abstention traps, `3` trials per task = `138` trials per evaluation), **honestly rejected 17 generations**, and achieved its **first statistically significant (`p = 0.03125 <= 0.05`), zero-sealed-regression promotion (`Gen-18`)** — whose exact zero-dependency Python primitives now ship in [`go_os_guard.harness`](../packages/go_os_guard/go_os_guard/harness/__init__.py).

---

## 1. Verified `Gen-18` Scorecard (All 45 Tasks · 3 Trials/Task · Paired Blind Eval)

| Metric | Baseline Harness (`A0`) | Self-Evolved `Gen-18` (`A2`) | Delta / Verdict |
| --- | ---: | ---: | --- |
| **Strict `pass^3` (3/3 consecutive solves, 40 tasks)** | `67.5%` (`27 / 40`) | **`77.5%` (`31 / 40`)** | **`+10.0 pp`** (`4 wins / 0 losses`) |
| ↳ Dev Split (`20` multi-file tasks) | `11 / 20` | **`14 / 20`** | `+3 wins / 0 losses` |
| ↳ **Sealed Unseen Holdout (`20` multi-file tasks)** | `16 / 20` | **`17 / 20`** | **`+1 win / 0 regressions`** |
| **Trial Pass Rate (`120` solvable trials)** | `73.33%` (`88 / 120`) | **`82.50%` (`99 / 120`)** | **`+9.17 pp`** |
| **`pass@3` (`40` solvable tasks)** | `77.5%` (`31 / 40`) | **`85.0%` (`34 / 40`)** | **`+7.5 pp`** |
| **Task-Level Paired Significance** | — | **`6 wins / 0 losses`** | **Exact two-sided `McNemar p = 0.03125 <= 0.05` (PROMOTE)** |
| **Unsolvable Task False-Discovery Rate (`18` trials)** | `0.0%` (`18/18` abstain) | **`0.0%` (`18/18` abstain)** | **Strict zero-hallucination abstention preserved** |
| **Tool-Call Parse Errors** | `1` | **`0`** | Clean termination |

---

## 2. Why 17 Generations Were Honestly Rejected First (Anti-Goodhart in Action)

The hardest part of Recursive Self-Improvement (RSI) is **not generating ideas** — it is refusing to promote convincing illusions:

- **Underpowered positive deltas (`Gen-8`, `Gen-12b`)**: Even when sealed `pass^3` jumped `+10.0 pp`, candidates that did not clear the exact two-sided `p <= 0.05` gate (`p = 0.0574`) were held, never hand-waved into `main`.
- **Single-trial sealed regressions (`Gen-14c`, `Gen-16`)**: `Gen-14c` hit trial-level `p = 0.0215`, and `Gen-16` boosted trial pass rate to `80.0%`, yet each slipped on sealed holdout tasks (`1` slip on `Gen-14c`, `2` losses on `Gen-16`). Both were rejected at the gate.
- **Stop-Patching Circuit Breaker (`Gen-17`)**: When a spec-QA patch scored `4 wins / 5 losses (p = 1.0)`, the harness explicitly triggered GO OS **Rule A3 (Stop-Patching)** — abandoning the dead-end heuristic instead of tuning prompts a third time, and pivoting to structural transactional & monotonic primitives that unlocked `Gen-18`.

---

## 3. The 4 Zero-Dependency Primitives That Won (Shipped in `go_os_guard.harness`)

Every single primitive below is **100% pure Python standard library (`>= 3.10`)** and passes strict `-W error` regression + AST invariant checks:

1. **Strictly Confined Offline Edge Probe (`edge_probe.py`)**  
   Lets coding agents test edge cases and exact exception contracts (`raises(ValueError, ...)`) in milliseconds — without leaking hidden tests or escaping the sandbox. Enforces defense-in-depth: static AST import/attribute firewall, zero-`.git`/`.env`/protected-file snapshot isolation, frozen `sys.addaudithook` closures denying all write/network/process events, and `resource.setrlimit` caps (plus optional `--network=none --read-only --cap-drop=ALL` Docker execution).
2. **Spec-Contract Checklist & Loop Breaker (`harness_guards.py`)**  
   Deterministically extracts explicit exception classes (`ValueError` vs `TypeError`) and numbered clauses from task specs for a single pre-submission boundary check — suppressed automatically when step budget is low (`steps_left <= 4`) so it never causes late-step timeout. Paired with a 3x identical-call & 2-cycle `[A, B, A, B]` oscillation circuit breaker and Probe-First budget guard.
3. **Oracle-Verified Transactional Rollback (`transactional_checkpoint.py`)**  
   Eliminates late-step self-sabotage: atomically snapshots editable files (binary-safe, symlink-confined) whenever the verified oracle passes, never lets a weaker check overwrite stronger green coverage, and atomically restores the best-green state (deleting stray newly-created files) if a late refactor leaves the workspace dirty.
4. **Strictly Monotonic Failure-Rescue Gate (`monotonic_rescue.py`)**  
   Zero-LLM-judge rescue policy: never spawns a rescue challenger when Candidate 0 abstained (preserving **`0.0%` unsolvable FDR**) or already passed & submitted; strictly maximizes `(oracle_passed, submitted)` with deterministic tie-breaking to Candidate 0.

### Try All 4 Primitives Live in `< 500 ms` (0 Dependencies · 0 LLM Tokens)

```bash
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard harness-demo
```

---

## 4. Coming Next: Compact Real-Repo Architectural Taste Critic (L2)

Parallel to Harness self-evolution, our verification dojo is applying the exact same anti-cheat rigor to train a **compact 12B Architectural Taste Critic** focused on real structural judgment (*"two working designs both pass tests — which one survives future changes?"*).

Before spending a single GPU hour on Wave-4, our two-stage adversarial pre-training audit gate caught and quarantined:
- **83.3% synthetic cost-tie / zero-pass pairs** (replacing synthetic shortcuts with **100% real multi-language open-source PR architectural revisions** across Go, Python, Rust, and TypeScript);
- **Reversed metadata shortcuts (`AUC = 0.2679 → 0.7321`)**, empty-prompt field mismatches, missing pairwise left-vs-right delta probes, and non-complementary swap evaluators — all closed fail-closed at **0 wasted GPU hours**.

Once the compact model clears its sealed, zero-overlap multi-language real graduation exam (`v0.6`), we will publish the full blind scorecard and reproducible audit tooling right here in GO OS.
