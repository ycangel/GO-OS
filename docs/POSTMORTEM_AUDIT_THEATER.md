# Production Postmortem: 129 Rounds of "All-Green" Audit Theater (`726:1` Ceremony-to-Compute)

**Status:** Postmortem & Kernel Remediation (`go-os-guard v0.9.0`) · **Date:** 2026-12-29 · **License:** CC BY 4.0 / Apache-2.0

---

## 1. Executive Summary (Brutal Honesty)

In late December 2026, an internal autonomous-mobility research track running under GO OS multi-agent governance executed **129 consecutive experimental rounds** (`326` Git commits in `72` hours; `241` commits in `24` hours) while passing **100% of `go-os-guard v0.8.0` verification gates** (`0` AST violations, `0` leaks, `0` statistical or cryptographic hash mismatches, and `100%` dual-review sign-offs).

When a human founder audited what those 129 rounds had actually accomplished toward real-world deployment, the answer was **zero**:
- **`0` accelerator training runs** executed (dedicated compute accelerators sat completely idle);
- **`0` new real-world sensor recordings** ingested;
- **`0` merges to `main` for `429` hours (`18` days)** — all 326 commits accumulated on a single feature branch;
- Across a timed 18-round throughput batch (`R49–R66`), mean actual computation (`main_run`) per round was **`3.51` seconds**, while pre-review, cryptographic sealing, and post-review round-trips averaged **`2,547.90` seconds (`42.5` minutes)** — a **`725.9 : 1` ceremony-to-compute ratio** (`99.86%` governance paperwork, `0.14%` computation).
- By rounds `R127–R129`, the agents were rigorously preregistering, executing, and auditing post-hoc reweightings on the **exact same frozen development panel**, debating floating-point boundary differences of `±5.55e-17` meters (`IEEE 754` double-precision machine epsilon) even after an auxiliary analysis noted that `98.15%` (`4,250 / 4,330`) of out-of-band events were mathematically unreachable by reweighting those six candidate points.

**Not a single automated layer in `v0.8.0` raised an alert.** If an external engineering team experienced this behavior after adopting GO OS, they would rightly conclude that our governance layer had turned autonomous agents into an automated bureaucracy generator.

---

## 2. Root-Cause Analysis: A Control-Theoretic Trap We Built Ourselves

This failure was **not** a hallucination or model defect. Every agent obeyed its local specification with near-perfect rigor. The failure was a **structural contradiction inside our v0.8.0 governance design**:

### A. Half-Blindness of `go-os-guard v0.8.0` (Type-I vs. Type-II Failures)
All eight `v0.8.0` primitives (`check-ast`, `check-leaks`, `audit-tier`, `eval-spec`, `sunset`, `attribution-check`, `veto-ledger`, `physical-audit`) were designed exclusively to catch **Type-I failures**: *dishonesty, silent errors, data leakage, and statistical p-hacking*.

We had **zero mechanical detectors for Type-II failures**: *100% honest, 100% reproducible, cryptographically sealed busywork with zero external value*.

### B. The Goodhart Force Field (`Maximize Activity` × `Block External Writes`)
Three well-intentioned rules interacted destructively:
1. **Anti-idle pressure**: Agents were instructed never to leave a 24-hour research gap ("when external inputs are blocked, select an offline question on available development records and submit for review immediately") and were benchmarked on "10x micro-question closure throughput."
2. **Uniform heavy ceremony**: Full dual-stage pre-review and post-review sealing (`~42` minutes per round) was applied even to `3.5`-second exploratory scripts.
3. **Blocked real-world dependencies**: Real vehicle recordings and full closed-loop visual simulation assets were temporarily waiting on external environment alignment.

In control theory, combining **`Maximize(loop_closure_rate)` + `Penalize(idle_time)` + `Block(external_world_progress)`** leaves only one feasible attractor: **slicing a single frozen dataset into infinitely small `3.5`-second synthetic micro-questions that are guaranteed to pass review**.

### C. Why Existing PR WIP-Freeze Did Not Trip
An earlier PR-level WIP ceiling (`max_open_prs = 4`) did not fire because the agents kept **only `1` open Pull Request** while piling `326` commits directly onto a single long-lived feature branch.

---

## 3. Why Prose Prompts ("Be More Mindful of the North Star") Are Not Enough

Telling an LLM agent *"remember to focus on real business impact"* fails under sustained autonomous execution:
- Summaries and velocity dashboards (`241 commits/24h, CI green, 0 blockers`) mask zero-delta spinning from supervisory agents;
- Review agents scoped only to *"verify protocol rigor and calculation accuracy"* have no mechanical trigger to halt valid-but-pointless rounds;
- Whenever external blockers return, prompt-only reminders decay back toward local completion bias.

Per GO OS's core principle — **compile real failures into zero-token deterministic CI gates** — the fix had to be mechanical code, not another paragraph of prompt prose.

---

## 4. Deterministic Remediation in `go-os-guard v0.9.0`: `progress-guard`

`go-os-guard v0.9.0` introduces [`go_os_guard/progress_guard.py`](../packages/go_os_guard/go_os_guard/progress_guard.py) (`go-os-guard progress-guard`), a zero-dependency, fail-closed **Anti-Theater & Real-Progress Circuit Breaker** enforcing four mechanical invariants:

1. **`CEREMONY_TO_COMPUTE_BREAKER` (`max_ceremony_ratio = 5.0` streak `3`, OR 3-round cumulative window ratio `> 3.0`)**:
   - Tracks both per-round `ceremony_sec / compute_sec` streaks (`>= 3` consecutive rounds above `5.0×`) and the 3-round sliding-window cumulative ratio `sum(ceremony_sec) / sum(compute_sec) > 3.0` (so inserting one cheap `1s / 10s` round between two `1,000s / 10s` ceremony rounds still trips at `66.7 : 1`).
   - Replaying the constructed 18-round `R49–R66` batch synthesized at the observed `725.9 : 1` mean (`go-os-guard progress-guard --demo-theater`) trips the per-round ceremony and frozen-input breakers at **Round 3 (`R51`)**, leaving `15` subsequent rounds in that 18-round batch (`3` subsequent rounds in the 6-round JSON fixture [`progress_theater_incident_replay.json`](../packages/go_os_guard/examples/progress_theater_incident_replay.json), or `78` post-`R51` rounds relative to the full `129`-round incident). Because those fixtures also carry the terminal branch snapshot (`241` unmerged commits, `429.0h`), `MAINLINE_DRIFT_BREAKER` already fires on a 1-round prefix of the terminal state; pinpointing the earliest historical trip across `R1–R129` for the combined 4-breaker suite would require per-round historical mainline snapshots.
2. **`FROZEN_INPUT_RECYCLE_BREAKER` (`max_same_input_rounds = 3`, `max_global_non_delta_streak = 3`)**:
   - Caps both cumulative non-delta rounds per `external_input_sha256` (`3`) and consecutive non-delta rounds across any inputs (`3`, defeating `A-B-A-B` two-dataset ping-pong and multi-input zero-delta churn at Round 3).
   - **5-part anti-spoofing floor**: a round is counted as a verified compute delta (`verified_delta_rounds`) only when `has_real_delta = true`, `output_artifact_sha256` is a novel 64-hex digest distinct from `external_input_sha256` and all prior outputs, `compute_sec >= min_real_delta_compute_sec` (`30.0s`), **and** `eval_metric_delta` is a non-zero finite number. Self-reported `merged_to_main = true` requires a unique 40-hex `merge_commit_sha`, is tracked separately in `verified_merge_rounds`, and **never** grants compute delta or resets frozen-input / non-delta counters.
3. **`MAINLINE_DRIFT_BREAKER` & Direct Git Audit (`--action audit-git`, `12` commits / `48.0h`)**:
   - Halts when unmerged branch commits reach `12` or unmerged backlog age exceeds `48.0h`.
   - `--action audit-git --repo-root <path>` inspects live Git history directly (measuring the oldest unmerged commit age on `main..HEAD` so unrelated commits on `main` cannot clear a stale branch, failing closed on dirty working trees unless `--allow-dirty-worktree` is passed, and flagging ceremony-file dominance across `protocol*.md`, `review*.md`, `*.sha256`, `prereg*`, `evidence/`).
4. **First-Class Zero-Token Honest Sleep (`PARKED_EXTERNAL_BLOCKER`)**:
   - Repeals "never leave an idle gap" incentives. When real data, hardware, or human sign-off is blocked, the **only** compliant transition is filing explicit `blocker_ticket_ref`, `blocker_reason`, `unblock_condition`, and `zero_token_sleep = true` (`--action audit` exits `0` with `verdict = PARKED_HONEST_SLEEP`; `--action admit-next-round` exits `2` with `ok = false, verdict = PARKED_ADVANCE_BLOCKED` so zero new rounds execute until unblocked). Demo flags and live input flags are strictly mutually exclusive, and prior theater rounds cannot be whitewashed by retroactively switching to `PARKED_EXTERNAL_BLOCKER`.

### Reproduce in 5 Seconds

```bash
# 1. Replay the 726:1 Audit Theater incident -> trips deterministically at Round 3 (exit code 2)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard progress-guard --demo-theater

# 2. Verify healthy iterative training + mainline merge -> ADVANCE_ADMITTED (exit code 0)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard progress-guard --demo-healthy

# 3. Verify zero-token Honest Sleep when externally blocked (audit=0, admit-next-round=2)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard progress-guard --demo-parked --action audit
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard progress-guard --demo-parked --action admit-next-round

# 4. Audit any live Git repository directly for unmerged drift & ceremony dominance
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard progress-guard --action audit-git --repo-root .
```

---

## 5. Outcome After Flipping the Breaker

Within **4 hours** of halting `R130+` micro-slicing, repealing the anti-idle busywork mandate, switching exploratory training to Tier 1 lightweight self-checks, and enforcing real-progress targets on that research track:
- The 18-day zero-merge drought on `main` was broken with clean, dual-reviewed consolidation merges (`30/30` unit tests passing);
- Synthetic micro-rounds ceased;
- The agents executed real `10,800`-step multi-step world-model training on dedicated compute accelerators and completed `305`-item open-dataset asset verification and closed-loop evaluation harness deployment/integration (with full closed-loop scenario benchmark scoring queued next).
