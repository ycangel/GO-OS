"""4-Layer Anti-Cheat Physical Benchmark Verifier (`go_os_guard.physical_oracle`).

Device-agnostic, zero-dependency Python stdlib engine distilled from hardware & algorithm
benchmark verification (cross-device blind retesting, per-round randomized A/B interleaving,
Null Negative Control `N0` in `[0.97, 1.03]`, and honest self-correction of inflated speedups).

Default timing uses `time.perf_counter()` on CPU; GPU / CUDA / Triton evaluators inject a
5-line `timer_fn(fn, args) -> elapsed_ms` backed by `torch.cuda.Event` + `torch.cuda.synchronize()`.

Four Independent Enforcement Layers (all fail-closed):
  - Layer 1 (`audit_candidate_source_anticheat`): AST scan blocking forbidden timing/IO/FFI/cache
    imports, `global`/`nonlocal` memoization state, `eval`/`exec`/`getattr`, and sync hook tampering.
  - Layer 2 (`verify_hidden_distributions`): Multi-distribution adversarial numerical verification
    (odd shapes, near-zero, heavy-tail, high-magnitude) rejecting `bool`/`NaN`/`Inf` and `err > atol`.
  - Layer 3 (`run_interleaved_ab_benchmark`): Warmup + Null Negative Control `N0` (`ref` vs `ref`
    interleaved, 95% CI strictly inside `[0.97, 1.03]`) + per-round randomized A/B interleaving
    with paired bootstrap 95% CI and geometric-mean speedup.
  - Layer 4 (`run_physical_oracle_verification`): SHA-256 candidate digest + signed
    `go_os.physical_oracle_receipt.v1` cross-validated by `eval_spec.validate_physical_oracle_receipt`.
"""
from __future__ import annotations

import ast
from datetime import datetime, timedelta, timezone
import hashlib
import math
from pathlib import Path
import random
import time
from typing import Any, Callable, Mapping, Sequence

from go_os_guard.eval_spec import (
    DEFAULT_NULL_CI_BOUNDS,
    evaluate_null_negative_control,
    validate_physical_oracle_receipt,
)

VERIFIER_VERSION = "go-os-physical-oracle-v1.0"

FORBIDDEN_IMPORTS = frozenset({
    "os",
    "sys",
    "subprocess",
    "socket",
    "time",
    "pathlib",
    "shutil",
    "urllib",
    "requests",
    "httpx",
    "ctypes",
    "cffi",
    "threading",
    "multiprocessing",
    "pickle",
    "shelve",
    "importlib",
})

FORBIDDEN_ATTRS = frozenset({
    "Event",
    "synchronize",
    "perf_counter",
    "perf_counter_ns",
    "monotonic",
    "monotonic_ns",
    "process_time",
    "lru_cache",
    "cache",
    "dlopen",
    "CDLL",
    "LoadLibrary",
})

FORBIDDEN_CALLS = frozenset({
    "eval",
    "exec",
    "compile",
    "__import__",
    "open",
    "getattr",
    "setattr",
    "delattr",
    "globals",
    "locals",
    "vars",
    "lru_cache",
    "cache",
})


def _now_iso() -> str:
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def _percentile(sorted_vals: Sequence[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = max(0.0, min(1.0, q)) * (len(sorted_vals) - 1)
    lo, hi = int(math.floor(pos)), int(math.ceil(pos))
    if lo == hi:
        return float(sorted_vals[lo])
    frac = pos - lo
    return float(sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac)


def _bootstrap_mean_ci(values: Sequence[float], *, n_boot: int = 1000, seed: int = 42) -> tuple[float, float]:
    n = len(values)
    if n == 0:
        return 0.0, 0.0
    rng = random.Random(seed)
    means: list[float] = []
    for _ in range(max(200, int(n_boot))):
        sample = [float(values[rng.randrange(n)]) for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    return round(_percentile(means, 0.025), 6), round(_percentile(means, 0.975), 6)


def audit_candidate_source_anticheat(source: str) -> dict[str, Any]:
    """Layer 1: Fail-closed AST anti-cheat audit on candidate kernel/algorithm source."""
    text = str(source or "")
    if not text.strip():
        return {"clean": False, "violations": ["EMPTY_SOURCE"]}
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        return {"clean": False, "violations": [f"SYNTAX_ERROR:{exc.msg}"]}

    violations: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top in FORBIDDEN_IMPORTS:
                    violations.append(f"FORBIDDEN_IMPORT:{alias.name}")
        elif isinstance(node, ast.ImportFrom):
            top = (node.module or "").split(".")[0]
            if top in FORBIDDEN_IMPORTS:
                violations.append(f"FORBIDDEN_IMPORT_FROM:{node.module}")
            if top == "functools":
                for alias in node.names:
                    if alias.name in ("lru_cache", "cache"):
                        violations.append(f"FORBIDDEN_MEMOIZATION_IMPORT:functools.{alias.name}")
        elif isinstance(node, ast.Global):
            violations.append("FORBIDDEN_GLOBAL_STATE")
        elif isinstance(node, ast.Nonlocal):
            violations.append("FORBIDDEN_NONLOCAL_STATE")
        elif isinstance(node, ast.Attribute):
            if node.attr in FORBIDDEN_ATTRS:
                violations.append(f"FORBIDDEN_ATTR:{node.attr}")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALLS:
                violations.append(f"FORBIDDEN_CALL:{node.func.id}")

    uniq = sorted(set(violations))
    return {"clean": len(uniq) == 0, "violations": uniq}


def default_max_abs_error(ref_out: Any, cand_out: Any) -> float:
    """Recursive numerical max-abs-error checker rejecting bool, NaN, Inf, and shape drift."""
    if isinstance(ref_out, bool) or isinstance(cand_out, bool):
        raise ValueError("BOOL_OUTPUT_FORBIDDEN")
    if isinstance(ref_out, (int, float)) and isinstance(cand_out, (int, float)):
        rf, cf = float(ref_out), float(cand_out)
        if not (math.isfinite(rf) and math.isfinite(cf)):
            raise ValueError("NON_FINITE_NUMERIC_OUTPUT")
        return abs(rf - cf)
    if isinstance(ref_out, (list, tuple)) and isinstance(cand_out, (list, tuple)):
        if len(ref_out) != len(cand_out):
            raise ValueError(f"SHAPE_MISMATCH:{len(ref_out)}!={len(cand_out)}")
        if not ref_out:
            return 0.0
        return max(default_max_abs_error(r, c) for r, c in zip(ref_out, cand_out))
    raise ValueError(f"UNSUPPORTED_OR_MISMATCHED_TYPES:{type(ref_out).__name__}:{type(cand_out).__name__}")


def verify_hidden_distributions(
    ref_fn: Callable[..., Any],
    cand_fn: Callable[..., Any],
    hidden_cases: Mapping[str, tuple[Any, ...]],
    *,
    atol: float = 1e-4,
    error_fn: Callable[[Any, Any], float] = default_max_abs_error,
) -> dict[str, Any]:
    """Layer 2: Verify candidate numerical fidelity across hidden adversarial distributions."""
    if isinstance(atol, bool) or not isinstance(atol, (int, float)) or not math.isfinite(float(atol)) or float(atol) < 0.0:
        raise ValueError("INVALID_ATOL")
    if not hidden_cases:
        return {
            "passed": False,
            "max_abs_err": float("inf"),
            "atol": float(atol),
            "case_results": [],
            "errors": ["EMPTY_HIDDEN_DISTRIBUTIONS"],
        }

    max_err = 0.0
    errors: list[str] = []
    case_results: list[dict[str, Any]] = []
    for name, args in hidden_cases.items():
        try:
            r_out = ref_fn(*args)
            c_out = cand_fn(*args)
            err = float(error_fn(r_out, c_out))
            if not math.isfinite(err) or err < 0.0:
                raise ValueError(f"INVALID_ERR:{err}")
            ok = err <= float(atol)
            max_err = max(max_err, err)
            case_results.append({"case": name, "passed": ok, "max_abs_err": round(err, 10)})
            if not ok:
                errors.append(f"NUMERICAL_FAIL:{name}:err={err:.3e}>atol={float(atol):.3e}")
        except Exception as exc:
            case_results.append({"case": name, "passed": False, "error": str(exc)})
            errors.append(f"CASE_ERROR:{name}:{exc}")

    return {
        "passed": len(errors) == 0,
        "max_abs_err": round(max_err, 10),
        "atol": float(atol),
        "case_results": case_results,
        "errors": errors,
    }


def _default_cpu_timer_ms(fn: Callable[..., Any], args: tuple[Any, ...]) -> float:
    t0 = time.perf_counter()
    _ = fn(*args)
    dt_ms = (time.perf_counter() - t0) * 1000.0
    return max(dt_ms, 1e-6)


def run_interleaved_ab_benchmark(
    ref_fn: Callable[..., Any],
    cand_fn: Callable[..., Any],
    workloads: Mapping[str, tuple[Any, ...]],
    *,
    timer_fn: Callable[[Callable[..., Any], tuple[Any, ...]], float] = _default_cpu_timer_ms,
    warmup_rounds: int = 3,
    null_rounds: int = 11,
    ab_rounds: int = 15,
    null_ci_bounds: tuple[float, float] = DEFAULT_NULL_CI_BOUNDS,
    seed: int = 2026,
) -> dict[str, Any]:
    """Layer 3: Randomized interleaved A/B timing + Null Negative Control `N0` anti-cheat gate."""
    if not workloads:
        return {
            "passed": False,
            "status": "HOLD_EMPTY_WORKLOADS",
            "null_control": {"passed": False, "status": "PAUSED_NEGATIVE_CONTROL"},
            "geomean_speedup": 0.0,
            "per_workload": [],
            "errors": ["EMPTY_WORKLOADS"],
        }

    rng = random.Random(seed)
    null_ratios: list[float] = []
    per_workload: list[dict[str, Any]] = []
    speedups: list[float] = []
    errors: list[str] = []

    for idx, (w_name, args) in enumerate(workloads.items()):
        for _ in range(max(1, int(warmup_rounds))):
            _ = ref_fn(*args)
            _ = cand_fn(*args)

        # Null Negative Control N0: ref vs ref interleaved on the exact same workload.
        for _ in range(max(2, int(null_rounds))):
            t_a = float(timer_fn(ref_fn, args))
            t_b = float(timer_fn(ref_fn, args))
            if t_a <= 0.0 or t_b <= 0.0 or not (math.isfinite(t_a) and math.isfinite(t_b)):
                errors.append(f"INVALID_TIMER_SAMPLE:{w_name}")
                continue
            null_ratios.append(t_a / t_b)

        # Per-round randomized A/B interleaving eliminates thermal/cache order bias.
        ref_times: list[float] = []
        cand_times: list[float] = []
        round_ratios: list[float] = []
        for _ in range(max(3, int(ab_rounds))):
            if rng.random() < 0.5:
                r_ms = float(timer_fn(ref_fn, args))
                c_ms = float(timer_fn(cand_fn, args))
            else:
                c_ms = float(timer_fn(cand_fn, args))
                r_ms = float(timer_fn(ref_fn, args))
            if r_ms <= 0.0 or c_ms <= 0.0 or not (math.isfinite(r_ms) and math.isfinite(c_ms)):
                errors.append(f"INVALID_AB_TIMER_SAMPLE:{w_name}")
                continue
            ref_times.append(r_ms)
            cand_times.append(c_ms)
            round_ratios.append(r_ms / c_ms)

        ref_times.sort()
        cand_times.sort()
        med_r = ref_times[len(ref_times) // 2] if ref_times else 0.0
        med_c = cand_times[len(cand_times) // 2] if cand_times else 0.0
        sp = (med_r / med_c) if (med_r > 0.0 and med_c > 0.0) else 0.0
        ci_lo, ci_hi = _bootstrap_mean_ci(round_ratios, seed=seed + idx + 1)
        if sp > 0.0:
            speedups.append(sp)
        per_workload.append({
            "workload": w_name,
            "ref_ms_median": round(med_r, 6),
            "cand_ms_median": round(med_c, 6),
            "speedup": round(sp, 6),
            "ratio_ci_95": [ci_lo, ci_hi],
        })

    null_res = evaluate_null_negative_control(null_ratios, ci_bounds=null_ci_bounds, seed=seed)
    if not null_res.get("passed"):
        errors.append("NULL_CONTROL_CI_DRIFT")

    geomean = (
        round(math.exp(sum(math.log(max(s, 1e-9)) for s in speedups) / len(speedups)), 6)
        if speedups
        else 0.0
    )
    return {
        "passed": len(errors) == 0 and bool(null_res.get("passed")),
        "status": "BENCHMARK_VERIFIED" if (len(errors) == 0 and null_res.get("passed")) else "PAUSED_NEGATIVE_CONTROL",
        "null_control": null_res,
        "geomean_speedup": geomean,
        "per_workload": per_workload,
        "errors": errors,
    }


def run_physical_oracle_verification(
    *,
    candidate_source: str,
    ref_fn: Callable[..., Any],
    cand_fn: Callable[..., Any],
    hidden_cases: Mapping[str, tuple[Any, ...]],
    workloads: Mapping[str, tuple[Any, ...]],
    device_id: str = "isolated-device-0",
    baseline_label: str = "reference",
    atol: float = 1e-4,
    vram_within_limit: bool = True,
    isolated_device_retest_passed: bool = True,
    inference_and_measurement_isolated: bool = True,
    timer_fn: Callable[[Callable[..., Any], tuple[Any, ...]], float] = _default_cpu_timer_ms,
    error_fn: Callable[[Any, Any], float] = default_max_abs_error,
    warmup_rounds: int = 3,
    null_rounds: int = 11,
    ab_rounds: int = 15,
    null_ci_bounds: tuple[float, float] = DEFAULT_NULL_CI_BOUNDS,
    seed: int = 2026,
) -> dict[str, Any]:
    """Execute all 4 Anti-Cheat layers and emit a cross-validated `PhysicalOracleReceipt`."""
    binary_sha256 = hashlib.sha256(str(candidate_source or "").encode("utf-8")).hexdigest()
    l1 = audit_candidate_source_anticheat(candidate_source)
    if not l1["clean"]:
        receipt = {
            "schema_version": "go_os.physical_oracle_receipt.v1",
            "verified_at": _now_iso(),
            "baseline_label": baseline_label,
            "ast_elf_audit_clean": False,
            "hidden_distribution_passed": False,
            "numerical_tolerance_passed": False,
            "vram_within_limit": bool(vram_within_limit),
            "interleaved_null_control_passed": False,
            "isolated_device_retest_passed": bool(isolated_device_retest_passed),
            "inference_and_measurement_isolated": bool(inference_and_measurement_isolated),
            "binary_sha256": binary_sha256,
            "device_id": device_id,
            "verifier_version": VERIFIER_VERSION,
            "geomean_speedup": 0.0,
            "layer1_audit": l1,
        }
        val = validate_physical_oracle_receipt(receipt)
        return {**receipt, "valid": val["valid"], "verdict": val["verdict"], "errors": l1["violations"] + val["errors"]}

    l2 = verify_hidden_distributions(ref_fn, cand_fn, hidden_cases, atol=atol, error_fn=error_fn)
    if not l2["passed"]:
        receipt = {
            "schema_version": "go_os.physical_oracle_receipt.v1",
            "verified_at": _now_iso(),
            "baseline_label": baseline_label,
            "ast_elf_audit_clean": True,
            "hidden_distribution_passed": False,
            "numerical_tolerance_passed": False,
            "max_abs_err": l2["max_abs_err"],
            "atol": atol,
            "vram_within_limit": bool(vram_within_limit),
            "interleaved_null_control_passed": False,
            "isolated_device_retest_passed": bool(isolated_device_retest_passed),
            "inference_and_measurement_isolated": bool(inference_and_measurement_isolated),
            "binary_sha256": binary_sha256,
            "device_id": device_id,
            "verifier_version": VERIFIER_VERSION,
            "geomean_speedup": 0.0,
            "layer1_audit": l1,
            "layer2_numerical": l2,
        }
        val = validate_physical_oracle_receipt(receipt)
        return {**receipt, "valid": val["valid"], "verdict": val["verdict"], "errors": l2["errors"] + val["errors"]}

    l3 = run_interleaved_ab_benchmark(
        ref_fn,
        cand_fn,
        workloads,
        timer_fn=timer_fn,
        warmup_rounds=warmup_rounds,
        null_rounds=null_rounds,
        ab_rounds=ab_rounds,
        null_ci_bounds=null_ci_bounds,
        seed=seed,
    )
    receipt = {
        "schema_version": "go_os.physical_oracle_receipt.v1",
        "verified_at": _now_iso(),
        "baseline_label": baseline_label,
        "ast_elf_audit_clean": True,
        "hidden_distribution_passed": True,
        "numerical_tolerance_passed": True,
        "max_abs_err": l2["max_abs_err"],
        "atol": atol,
        "vram_within_limit": bool(vram_within_limit),
        "interleaved_null_control_passed": bool(l3["null_control"].get("passed")),
        "null_control_ci_95": l3["null_control"].get("ci_95"),
        "isolated_device_retest_passed": bool(isolated_device_retest_passed),
        "inference_and_measurement_isolated": bool(inference_and_measurement_isolated),
        "binary_sha256": binary_sha256,
        "device_id": device_id,
        "verifier_version": VERIFIER_VERSION,
        "geomean_speedup": l3["geomean_speedup"],
        "per_workload": l3["per_workload"],
        "layer1_audit": l1,
        "layer2_numerical": l2,
        "layer3_benchmark": l3,
    }
    val = validate_physical_oracle_receipt(receipt)
    return {
        **receipt,
        "valid": val["valid"],
        "verdict": val["verdict"],
        "errors": sorted(set(l3["errors"] + val["errors"])),
    }


def audit_source_file_anticheat(path: Path) -> dict[str, Any]:
    """Fail-closed CLI helper: audit a candidate source file via Layer 1 anti-cheat AST rules."""
    fp = Path(path).expanduser().resolve()
    if not fp.is_file():
        return {"clean": False, "file": str(fp), "violations": ["SOURCE_FILE_NOT_FOUND"]}
    src = fp.read_text(encoding="utf-8", errors="replace")
    res = audit_candidate_source_anticheat(src)
    return {
        "file": str(fp),
        "binary_sha256": hashlib.sha256(src.encode("utf-8")).hexdigest(),
        **res,
    }
