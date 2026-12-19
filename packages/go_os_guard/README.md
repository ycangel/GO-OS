# `go-os-guard` — Zero-Dependency Executable RSI Verification & Guardrail Kit

**Pure Python standard library (`>= 3.10`) · Zero third-party dependencies · Apache-2.0**

Part of [GO OS (Godel Organization Operating System)](../../README.md), originated by **PIX Moving**.

Prompt-only rules bloat context and still fail silently under real coding agents. `go-os-guard` turns recurring multi-agent failure modes into **deterministic, fail-closed, executable CI gates** that run in under a second on any Python repository.

---

## 30-Second Quickstart

Run directly without installing anything:

```bash
# 1. Scan any Python repository against GO-AST-000..010 + module line ceiling
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard check-ast \
  --repo-root packages/go_os_guard --max-file-lines 1500

# 2. Run the fail-closed public release leak & secret scanner
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard check-leaks \
  --repo-root packages/go_os_guard

# 3. Run GO-EVAL-SPEC v1.0 paired McNemar + family-clustered bootstrap + Pareto cost check
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard eval-spec \
  --action compare \
  --input-file packages/go_os_guard/examples/paired_eval_demo.json \
  --mechanism-verdict VERIFIED --independence-verdict VERIFIED

# 4. Route a PR change through the Two-Tier Cascade (`TIER1_STATIC_LENS` vs `TIER2_EXEC_SANDBOX`)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard audit-tier \
  --risk medium --tier1-verdict ADMIT_APPROVE --tier1-confidence 0.72

# 5. Run the 4-Layer Anti-Cheat Physical Benchmark Verifier demo (AST + Hidden Dist + Interleaved A/B + N0)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard physical-audit --demo --relaxed-demo-ci
```

Or install locally as a CLI (`go-os-guard`):

```bash
pip install -e packages/go_os_guard
go-os-guard check-ast --repo-root . --max-file-lines 1500
```

---

## What's Inside

### 1. Deterministic Python AST Invariants (`GO-AST-000..010`)
Zero LLM tokens, 0% prompt drift, fail-closed on syntax errors, symlink-confined, and repo-relative POSIX line ratchets (`--ratchet path/to/legacy.py:1600`):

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

Inline suppression requires an explicit `>= 6`-character justification: `# noqa: GO-AST-001 -- deliberate best-effort cleanup`. Bare `# noqa: GO-AST-001` is rejected.

### 2. Executable Skeptical Verifier (`go_os_guard.exec_verifier`)
- **Two-Tier Cascade (`decide_audit_tier`)**: Cheap static review on low-risk PRs; deterministic fail-closed escalation to an isolated executable sandbox on pre-release gates, protected paths, high/critical/unknown risk, missing full-suite evidence, invalid/low confidence, or any Tier-1 `BLOCK_CHANGES_REQUESTED`.
- **Zero-`.git` Isolated Sandbox (`export_zero_git_snapshot` + `SandboxedExecToolkit`)**: Hardened `git rev-parse --end-of-options` + `git archive` export (zero future history leakage), symlink escape confinement, secret env scrubbing, loopback-only network guard (blocking external IP/DNS, external `AF_UNIX`, and unknown socket families across both `run_probe_python` and `run_tests`), and recursive parallel `unittest discover`.
- **Probe-First Budget Controller (`ProbeBudgetController`)**: Forces black-box probing by Step 5, grants bounded `+1` repair allowances on `ImportError`/`SyntaxError` typos, and fails closed to `INSUFFICIENT_PROBE_EVIDENCE` if zero valid probes ran before budget exhaustion.

### 3. Anti-Goodhart Statistical Eval Engine (`go_os_guard.eval_spec`)
Implements `GO-EVAL-SPEC v1.0`:
- SHA-256 preregistration protocol lock before sampling;
- Pre-Race Bipolar Positive-Control Gate (`must_act` + `must_stop` canaries per arm);
- Null Negative Control (`A2 == A0` CI drift valve);
- Zero-Drop denominator (`pass + fail + abstain + exception`), symmetric infra-contamination valve (`> 5%`), paired 2x2 McNemar + family-clustered Bootstrap 95% CI, cost-sensitivity Pareto frontier (`0.5x / 1x / 3x`), and 4-layer `PhysicalOracleReceipt` validator.

### 4. 4-Layer Anti-Cheat Physical Benchmark Verifier (`go_os_guard.physical_oracle`)
Born from catching and downgrading an inflated **`3.61× → 2.00×`** hardware speedup claim via independent blind cross-device verification. Device-agnostic pure Python stdlib (CPU out of the box; plugs into `torch.cuda.Event` on an isolated verification GPU via a 5-line `timer_fn`):
- **Layer 1 (`audit_candidate_source_anticheat`)**: Fail-closed AST scan blocking timing/IO/FFI/memoization imports (`ctypes`, `lru_cache`, `time`, `os`, `subprocess`), `global`/`nonlocal` caching state, `eval`/`exec`/`getattr`, and sync hook tampering (`Event`, `synchronize`).
- **Layer 2 (`verify_hidden_distributions`)**: Multi-distribution numerical verification (odd shapes, near-zero, heavy-tail, high-magnitude) rejecting `bool`/`NaN`/`Inf` and `err > atol`.
- **Layer 3 (`run_interleaved_ab_benchmark`)**: Warmup + **Null Negative Control `N0`** (`ref` vs `ref` interleaved, 95% CI strictly inside `[0.97, 1.03]`, else `PAUSED_NEGATIVE_CONTROL`) + per-round randomized A/B interleaving with paired bootstrap 95% CI and geometric-mean speedup.
- **Layer 4 (`run_physical_oracle_verification`)**: SHA-256 candidate digest + signed `go_os.physical_oracle_receipt.v1` cross-validated by `eval_spec.validate_physical_oracle_receipt`.

### 5. Human Architecture Veto Ledger (`go_os_guard.veto_ledger`)
Turns *Human Sovereignty* into structured, leak-scanned JSONL data (`record_human_veto`, `mark_veto_distilled`, `summarize_veto_ledger`) tracking what bad proposals humans rejected, why, and which ones have been distilled into deterministic CI rules.

### 6. Public Release Leak Guard (`go_os_guard.public_leak_guard`)
Fail-closed scanner blocking personal home paths, API tokens, private key headers, real IPv4 addresses, non-example emails, and caller-specified forbidden terms (`--forbid-term` / `--forbid-file`).
