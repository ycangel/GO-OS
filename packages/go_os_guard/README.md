# `go-os-guard` — Zero-Dependency Anti-Cheat Evaluation & CI Guardrail Kit

**Pure Python standard library (`>= 3.10`) · Zero third-party dependencies · Apache-2.0**

Part of [GO OS](../../README.md), originated by **PIX Moving**.

> **Role in Continuous Cognition (`CI → CD → CC`)**: `go-os-guard` is the executable **Cognition Ledger** (`veto_ledger.py`, capturing human **Cognitive Sparks**) and **Cognitive Reflex** layer (`ast_guard.py`, `eval_spec.py`, `physical_oracle.py`, `exec_verifier.py`) of an organization's **Cognitive Twin** — turning verified human vetoes and open-source **Cognitive Crystals** into deterministic, zero-drift CI guardrails.

Prompt-only rules bloat agent context and still fail silently under real coding agents. `go-os-guard` compiles recurring AI-engineering failure modes into **deterministic, fail-closed CI gates and anti-cheat statistical evaluators** that run in milliseconds on any Python repository.

---

## 60-Second Deterministic Walkthrough (Zero Installation Required)

```bash
# 1. Catch 9 real AI-coding-agent bugs in <50ms (0 LLM tokens, exit code 2)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard check-ast \
  --repo-root packages/go_os_guard/examples/buggy_agent_snippet.py

# 2. Verify clean source passes with 0 findings + module line-ceiling check (exit code 0)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard check-ast \
  --repo-root packages/go_os_guard/go_os_guard --max-file-lines 1500

# 3. Anti-Goodhart Statistical Gate (default max-mcnemar-p=0.05 & all-weights Pareto):
#    3a. Underpowered N=6 (p=0.125 > 0.05) -> REFUSES to promote (HOLD_MCNEMAR_NOT_SIGNIFICANT, exit 2)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard eval-spec \
  --action compare \
  --input-file packages/go_os_guard/examples/paired_eval_underpowered_hold.json \
  --mechanism-verdict VERIFIED --independence-verdict VERIFIED

#    3b. Powered N=16 (n01=8, n10=0, p=0.0078 <= 0.05, CI > 0, positive across 0.5x/1x/3x cost) -> ADMITTED / PROMOTE (exit 0)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard eval-spec \
  --action compare \
  --input-file packages/go_os_guard/examples/paired_eval_demo.json \
  --mechanism-verdict VERIFIED --independence-verdict VERIFIED

# 4. 4-Layer Anti-Cheat Physical Benchmark Verifier:
#    4a. Cheat-injection demo (@lru_cache + time.perf_counter) -> REJECTED (exit 2)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard physical-audit --demo-cheat

#    4b. Noisy-host clock-drift demo (strict N0 catches host instability) -> REJECTED (exit 2)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard physical-audit --demo-drift

#    4c. Deterministic 4-layer walkthrough (real Layer 1/2 + seeded isolated-clock replay, strict N0 in [0.97, 1.03]) -> ADMITTED (exit 0)
#        (Optional: pass --demo-live-cpu to test your local unpinned CPU directly.)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard physical-audit --demo

# 5. Gen-18 Self-Evolving Agent Harness Live Demo (<500ms, 0 LLM tokens, exit 0)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard harness-demo

# 6. Autonomous Scaffolding Sunset (zero-regression DROP_CANDIDATE exit 0 vs critical VETO_KEEP exit 2)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard sunset --action eval-ablation \
  --input-file packages/go_os_guard/examples/sunset_demo_drop.json --trust-embedded-lock
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard sunset --action eval-ablation \
  --input-file packages/go_os_guard/examples/sunset_demo_keep.json --trust-embedded-lock

# 7. 5-Bucket 3-Proof Attribution & Dual-Mix Simpson's-Paradox Guard (flags +2.0 actual vs -2.0 standardized reversal, exit 2)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard attribution-check --action audit \
  --input-file packages/go_os_guard/examples/attribution_simpson_demo.json --fail-on-simpson

# 8. Anti-Theater Progress Circuit Breaker (trips 726:1 ceremony loop at Round 3 exit 2; admits healthy progress exit 0)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard progress-guard --demo-theater
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard progress-guard --demo-healthy
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard progress-guard --demo-parked --action audit
```

### Install as a CLI (`PEP 668`-Safe on Ubuntu 24.04 / Debian 12 / macOS)

```bash
# Option A: isolated CLI via pipx (recommended)
pipx install ./packages/go_os_guard
go-os-guard check-ast --repo-root . --max-file-lines 1500

# Option B: project virtual environment
python3 -m venv .venv && .venv/bin/pip install -e packages/go_os_guard
.venv/bin/go-os-guard check-ast --repo-root . --max-file-lines 1500
```

---

## Modules & Maturity Status

| Module | Status | Purpose |
| --- | --- | --- |
| `progress_guard.py` | **Stable (`0.9.0`)** | Deterministic Anti-Theater & Real-Progress Circuit Breaker (`CEREMONY_TO_COMPUTE_BREAKER`, `FROZEN_INPUT_RECYCLE_BREAKER` with `A-B-A-B` & `<30s` anti-spoofing, `MAINLINE_DRIFT_BREAKER`, live `--action audit-git`, and zero-token `PARKED_EXTERNAL_BLOCKER` Honest Sleep) |
| `harness/` (`edge_probe`, `harness_guards`, `transactional_checkpoint`, `monotonic_rescue`, `path_guard`) | **Stable (`0.8.0`)** | Gen-18 self-evolving coding-agent runtime primitives proven at `p = 0.03125` (`+10.0 pp pass^3`, 0 sealed regressions, `0.0%` unsolvable FDR): confined offline edge probe, spec-contract pre-submit checklist & loop breaker, binary-safe atomic workspace rollback, and strictly monotonic failure rescue |
| `ast_guard.py` (`GO-AST-000..010`) | **Stable (`0.8.0`)** | Zero-token Python AST CI invariants + repo-relative POSIX line ratchets + symlink confinement |
| `eval_spec.py` (`GO-EVAL-SPEC v1.0`) | **Stable (`0.8.0`)** | SHA-256 preregistration lock + `--expected-lock-sha256` verification, canonical `A3` strong-baseline anti-bypass, Bipolar Canary Gate, Null Control `N0`, paired McNemar (`p <= 0.05` default), family-clustered Bootstrap CI, `0.5× / 1× / 3×` Pareto cost frontier, split `unsolvable_fpr` / `false_discovery_rate_std` |
| `scaffolding_sunset.py` | **Stable (`0.8.0`)** | Autonomous Scaffolding Sunset & Crutch-Ablation Loop (`validate-manifest`, `check-triggers`, locked `TOST` / zero-regression `eval-ablation`, lifecycle state machine) |
| `attribution_guard.py` | **Stable (`0.8.0`)** | 5-Bucket 3-Proof Failure Attribution (`filtered_out` vs `generator_gap`), `undecided_to_error_false_blame_per_100`, Dual-Mix Simpson's-paradox guard (fail-closed on reversals or indeterminate weights under `--fail-on-simpson`), and caller-supplied pre-decision invariance verifier |
| `physical_oracle.py` | **Stable (`0.8.0`)** | 4-Layer Anti-Cheat Physical Verifier (AST cheat scan, hidden numerical distributions, randomized interleaved A/B + strict `N0 ∈ [0.97, 1.03]`, signed receipts) |
| `veto_ledger.py` & `public_leak_guard.py` | **Stable (`0.8.0`)** | Zero-PII Human Architecture Veto Ledger (`record` / `distill` / `summary`) + tracked-file secret/PII/IP/path & compiled-cache (`.pyc` / `__pycache__`) binary leak scanner |
| `exec_verifier.py` | **Experimental** | Two-Tier Cascade + zero-`.git` sandboxed probe verifier with hardened OOM/signal/timeout/empty/probe-local `NameError` isolation. *Requires full repository snapshots (`export_zero_git_snapshot`); running on truncated diff hunks without full files/tests yields near-zero recall.* |

---

## `GO-AST-000..010` Rule Reference

| Rule ID | Severity | What It Catches |
| --- | --- | --- |
| `GO-AST-000` | CRITICAL | `SyntaxError` (never silently skipped) |
| `GO-AST-001` | HIGH | Broad `except:` / `except Exception:` / tuple containing `Exception` silently swallowing errors (`pass` / `...`) |
| `GO-AST-002` | HIGH | `subprocess.*` or HTTP (`requests`/`httpx`/`urllib`) call missing explicit `timeout=` |
| `GO-AST-003` | HIGH | Mutable default argument (`[]`, `{}`, `set()`) |
| `GO-AST-004` | HIGH | `if x not in sys.path: sys.path.insert(0, x)` precedence bug in reused worker processes |
| `GO-AST-005` | CRITICAL | `subprocess.*(..., shell=True)` with dynamic command (positional or keyword `args=`) |
| `GO-AST-006` | CRITICAL | Security/verification/gate function failing open (`return True`) anywhere inside an `except` block |
| `GO-AST-007` | CRITICAL | Authenticated HTTP call (inline or variable `headers` in `requests`/`httpx`/`urllib`) without disabling 3xx redirects |
| `GO-AST-008` | HIGH | `mock.patch` / `patch.object` missing `autospec=True` / `spec=` / `spec_set=` |
| `GO-AST-009` | HIGH | Budget/cap/rate/threshold validator calling raw `float(...)` without both runtime `isinstance(..., bool)` rejection and `math.isfinite(...)` |
| `GO-AST-010` | HIGH | Naive `json.dumps(...)[:N]` slicing corrupting JSON structure |

Inline suppression requires an explicit `>= 6`-character justification (`# noqa: GO-AST-001 -- deliberate best-effort cleanup`); bare `# noqa: GO-AST-001` is rejected fail-closed.
