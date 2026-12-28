# Two-Tier Governance, Autonomous Scaffolding Sunset & Anti-Simpson Attribution (`go-os-guard v0.8.0`)

A practical engineering guide to four failure modes every self-improving agent team hits in production — and the zero-dependency Python primitives in [`packages/go_os_guard`](../packages/go_os_guard/README.md) built to stop them.

---

## 1. The Speed vs. Rigor Trap: Two-Tier Governance (`Fast-Lab` vs. `Release-Gate`)

**What goes wrong**: Teams either run no checks at all (shipping leaky experiments that fail in production) or apply full release-grade red-team sign-off to every 30-minute exploratory probe (spending most of wall-clock time on review overhead while missing trivial 1-line config bugs).

**The Fix**: Split governance into two explicit lanes:

| Lane | Scope | Required Gate | What Can Pass |
| --- | --- | --- | --- |
| **Tier 1 · Fast-Lab** | Daily exploratory probes, ablations, small-scale training runs | 4 inviolable guardrails (prod untouched, sealed holdouts unopened, bounded spend + zero secret leaks, no data leakage) + **5-minute live smoke test** (`>= 2` non-eval samples verifying wire request params & output parsing) | Minor non-confounding blemishes disclosed as `Known Limitations` — optimize for **hours per cycle, not days** |
| **Tier 2 · Release-Gate** | Unsealing blind graduation exams, swapping production/shadow weights, large-scale final training, public open-source releases | Full cryptographic preregistration lock (`--expected-lock-sha256`), strong simple baseline (`A3`) comparison, independent adversarial replay | Zero unresolved P0 blockers |

---

## 2. Stopping Over-Engineering: Autonomous Scaffolding Sunset (`go-os-guard sunset`)

**What goes wrong**: Teams keep stacking prompt rules, retry loops, and wrapper scripts for older base models. Months later, nobody knows which guardrails are load-bearing safety nets and which are dead weight slowing every request down.

**The Fix**: Classify every rule/wrapper in a manifest as either `PERMANENT_INVARIANT` (requires human L3 approval to touch) or `DISPOSABLE_SCAFFOLD` (with a toggle, black-box suite, and TTL). When a runtime fingerprint changes, a milestone ships, or TTL expires:

1. Freeze a SHA-256 preregistration lock over `KEEP` vs `DROP` arms, task IDs, seeds, model pins, critical tasks, and non-inferiority margin (`non_inferiority_delta`).
2. Run a paired leave-one-out ablation (`go-os-guard sunset --action eval-ablation`):
   - Any regression on a critical safety task -> **`VETO_KEEP`**.
   - Small sample (`unique_solvable_tasks < 50`, blocking seed-inflation bypasses) requires **strict `0` regressions** + measurable dividend (`loc_saved`, `p95_latency_saved_ms`, `avg_tokens_saved`) -> **`DROP_CANDIDATE`**.
   - Large sample (`unique_solvable_tasks >= 50`) runs family-clustered TOST equivalence inside `[-delta, +delta]`.
3. Advance through `ACTIVE -> QUARANTINED (canary soak) -> SUNSET_PR -> RETIRED`; on any canary P0 regression (`canary_p0_regressions > 0`), the state machine emits a rollback recommendation (`new_state="KEEP_RECERTIFIED"`, `reason="CANARY_P0_ROLLBACK"`, `rollback_required=True`) while leaving actual deployment rollback execution to your CI/CD or operator.

```bash
# Removing an obsolete crutch (0 regressions, saves 140 LOC & 180ms p95) -> DROP_CANDIDATE (exit 0)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard sunset --action eval-ablation \
  --input-file packages/go_os_guard/examples/sunset_demo_drop.json --trust-embedded-lock

# Dropping a load-bearing guardrail (regresses critical task T01) -> VETO_KEEP (exit 2)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard sunset --action eval-ablation \
  --input-file packages/go_os_guard/examples/sunset_demo_keep.json --trust-embedded-lock
```

---

## 3. Stopping Strawman Wins: Cryptographic Locks & Strong Simple Baseline (`A3`)

**What goes wrong**: A complex multi-agent workflow beats a weak `A0` baseline (`p < 0.05`) — only to tie or lose against a simple, well-tuned single-agent baseline (`A3`), or silently drop hard tasks from both arms to hide losses.

**The Fix (`go_os_guard.eval_spec` v0.8.0)**:
- **SHA-256 Preregistration Lock**: Freezes `arms`, `arm_roles`, `task_ids`, `family_map`, typed `seeds` (rejecting `1` vs `"1"` aliasing), `model_pins`, `unsolvable_task_ids`, `critical_task_ids`, and `non_inferiority_delta`. Passing `--expected-lock-sha256` fails closed on symmetric task deletions, swapped model pins, or edited thresholds.
- **Canonical `A3` Anti-Bypass**: Whenever `A3` is present in trials (or `--require-strong-baseline` / locked `arm_roles` is used), a candidate MUST beat BOTH `A0` AND `A3` with `p <= 0.05` and positive family-clustered bootstrap CI.
- **Exploratory Cap (`--exploratory`)**: Caps verdicts at `CANDIDATE_WATCH` so exploratory experiments never accidentally auto-promote.
- **Split False-Alarm Metrics**: Reports both `unsolvable_fpr` (false claims on unsolvable items) and `false_discovery_rate_std` (false claims / all positive claims).

---

## 4. Stopping Forced Blame & Mix-Shift Illusions: 5-Bucket Attribution (`go-os-guard attribution-check`)

**What goes wrong**: When an agent or autonomous planner fails, teams force every incident into "the ranker picked wrong" — inflating justification for expensive model retraining even when (a) no feasible candidate existed, (b) a filter deleted the good candidate before ranking, (c) the outcome depended on unrecorded counterfactual reactions by other agents, or (d) an aggregate metric improved solely because the new route/dataset had a different difficulty mix (Simpson's paradox).

**The Fix (`go_os_guard.attribution_guard`)**:
1. **5 Mutually Exclusive Buckets**: `justified_choice`, `missing_candidate` (explicitly split into `filtered_out` when `post_gen > 0` & `post_filter == 0` vs `generator_gap`), `verified_ranking_error` (requires **all 3 proofs simultaneously**: pre-decision delivered state, candidate present in logged pool, and strictly dominant executable alternative prior to interactive divergence), `interaction_assumption_dependent`, and `insufficient_evidence`.
2. **False-Blame Rate**: Reports `undecided_to_error_false_blame_per_100` so forced labeling cannot hide uncertainty.
3. **Dual-Mix Simpson's-Paradox Report**: Stratifies strictly by pre-decision visible features, reports **both** the actual mix over comparable strata (real target slice) and the fixed cross-domain standardized mix (true transfer), isolates unseen regimes under `novel_unresolved_strata`, and fails closed under `--fail-on-simpson` on both sign reversals and indeterminate checks (missing standardized weights, missing positive-weight strata, or zero comparable records).
4. **Pre-Decision Invariance Check (`--action invariance`)**: Given caller-constructed paired records (identical `pre_decision_digest`, mutated post-decision outcomes), verifies field types, non-empty string identifiers (`visible_candidate_ids` as a list of non-empty strings, allowing legitimate empty `[]` while rejecting malformed strings/booleans), and equality of `stratum`, `visible_candidate_ids`, and `selected_probe` (plus distinct `post_decision_digest` when provided or enforced via `--require-post-digest`). Note: this CLI verifies caller-supplied fields and digests; it does not execute the upstream planner or simulator itself.

```bash
# Exposes C02 filtered_out, 50/100 undecided->error forced blame, AND Simpson's paradox (+2.0 actual vs -2.0 fixed mix)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard attribution-check --action audit \
  --input-file packages/go_os_guard/examples/attribution_simpson_demo.json --fail-on-simpson
```

---

## Honest Scope & What Is Still Open

- **Runnable Today**: All four primitives above are pure Python stdlib (`0` third-party dependencies), covered by `-W error` unit and adversarial regression tests, `GO-AST-000..010`, and tracked-file leak and compiled-cache checks.
- **Open Work (Not Claimed as Finished Yet)**: Large-scale cross-repository executable bug-reproducer training weights and multi-domain public benchmark curves remain active research tracks scheduled for future releases (`v0.9.0+`). Numbers and demos in `examples/` are minimal reproducible fixtures illustrating gate behavior, not production productivity claims.
