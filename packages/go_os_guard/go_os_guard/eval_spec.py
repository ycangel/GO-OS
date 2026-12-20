"""GO-EVAL-SPEC v1.0 — Cross-Domain Equal-Budget Paired Evaluation & Anti-Leakage Engine.

Pure Python stdlib, Fail-Closed, Zero-Leak:
  1. SHA-256 Pre-Registration Protocol Lock before sampling.
  2. Pre-Race Bipolar Positive-Control Sanity Gate (`must_act` + `must_stop` per arm).
  3. Null Negative Control Gate (`A2 == A0` -> `PAUSED_NEGATIVE_CONTROL` if CI drifts).
  4. Zero-Drop Denominator (`attempted = pass + fail + abstain + exception`), independent FDR,
     and symmetric `PAUSED_INFRA_CONTAMINATION` valve (`infra_exception_rate > 5%`).
  5. Dual-Level Significance: per-task paired 2x2 McNemar + family-clustered shared-seed
     Paired Bootstrap 95% CI (eliminating pseudo-replication).
  6. Cost-Sensitivity Pareto Frontier (`0.5x / 1x / 3x`) with marginal & amortized all-in cost.
  7. Tripartite Verdict Separation (`outcome_verdict`, `mechanism_verdict`, `independence_verdict`).
  8. 4-Layer Hardware / Kernel Anti-Reward-Hacking `PhysicalOracleReceipt` validator.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
import random
import re
from typing import Any, Mapping, Sequence

VALID_OUTCOMES = frozenset({"pass", "fail", "abstain", "exception"})
VALID_TRIPARTITE_VERDICTS = frozenset({"VERIFIED", "FAILED", "UNVERIFIED"})
DEFAULT_NULL_CI_BOUNDS = (0.97, 1.03)
DEFAULT_MAX_INFRA_EXCEPTION_RATE = 0.05
DEFAULT_MAX_FDR = 0.10
DEFAULT_MAX_MCNEMAR_P = 0.05
_COST_ITEM_KEYS = ("uncached_input_usd", "cached_input_usd", "thinking_and_output_usd", "aux_calls_usd", "gpu_wall_usd")
_RE_SHA256_DIGEST = re.compile(r"^(?:sha256:)?[0-9a-fA-F]{64}$")


def _now_iso() -> str:
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def _strict_float(val: Any, *, field: str) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
        raise ValueError(f"INVALID_NUMERIC:{field}")
    return float(val)


def build_preregistration_lock(protocol: Mapping[str, Any]) -> dict[str, Any]:
    """Produce a deterministic SHA-256 lock over frozen evaluation protocol before sampling."""
    required = ("arms", "task_ids", "family_map", "seeds", "per_task_usd_cap", "per_task_wall_s", "model_pins")
    missing = [k for k in required if not protocol.get(k) and protocol.get(k) != 0]
    if missing:
        return {"ok": False, "error": "PREREGISTRATION_INCOMPLETE", "missing_fields": missing}

    raw_arms = protocol.get("arms")
    if not isinstance(raw_arms, (list, tuple)):
        return {"ok": False, "error": "INVALID_ARMS_TYPE"}
    arms = [str(a).strip() for a in raw_arms]
    if any(not a for a in arms) or len(set(arms)) < 2 or len(set(arms)) != len(arms):
        return {"ok": False, "error": "INSUFFICIENT_OR_DUPLICATE_ARMS"}

    raw_task_ids = protocol.get("task_ids")
    if not isinstance(raw_task_ids, (list, tuple)):
        return {"ok": False, "error": "INVALID_TASK_IDS_TYPE"}
    task_ids = [str(t).strip() for t in raw_task_ids]
    if not task_ids or any(not t for t in task_ids) or len(set(task_ids)) != len(task_ids):
        return {"ok": False, "error": "EMPTY_OR_DUPLICATE_TASK_IDS"}

    raw_fmap = protocol.get("family_map")
    if not isinstance(raw_fmap, Mapping):
        return {"ok": False, "error": "INVALID_FAMILY_MAP_TYPE"}
    family_map = {str(k).strip(): str(v or "").strip() for k, v in raw_fmap.items() if str(k).strip()}
    unmapped = [tid for tid in task_ids if tid not in family_map]
    if unmapped:
        return {"ok": False, "error": "UNMAPPED_TASK_FAMILIES", "unmapped_task_ids": unmapped}
    empty_fams = [tid for tid in task_ids if not family_map.get(tid)]
    if empty_fams:
        return {"ok": False, "error": "EMPTY_FAMILY_VALUE", "empty_task_ids": empty_fams}

    raw_seeds = protocol.get("seeds")
    if not isinstance(raw_seeds, (list, tuple)) or not raw_seeds:
        return {"ok": False, "error": "INVALID_OR_EMPTY_SEEDS"}
    norm_seeds: list[int | str] = []
    for s in raw_seeds:
        if isinstance(s, bool):
            return {"ok": False, "error": "INVALID_SEED_VALUE"}
        if isinstance(s, int):
            norm_seeds.append(s)
        else:
            s_str = str(s).strip()
            if not s_str:
                return {"ok": False, "error": "INVALID_SEED_VALUE"}
            norm_seeds.append(s_str)
    if len(set(norm_seeds)) != len(norm_seeds):
        return {"ok": False, "error": "DUPLICATE_SEEDS"}
    canonical_seeds = sorted(norm_seeds, key=lambda x: (isinstance(x, str), str(x) if isinstance(x, str) else x))

    raw_pins = protocol.get("model_pins")
    if not isinstance(raw_pins, Mapping):
        return {"ok": False, "error": "INVALID_MODEL_PINS_TYPE"}
    model_pins = {str(k).strip(): str(v or "").strip() for k, v in raw_pins.items() if str(k).strip()}
    missing_pins = [a for a in arms if not model_pins.get(a)]
    empty_extra_pins = [k for k, v in model_pins.items() if not v]
    if missing_pins or empty_extra_pins:
        return {
            "ok": False,
            "error": "MISSING_OR_EMPTY_MODEL_PINS",
            "missing_arms": sorted(set(missing_pins + empty_extra_pins)),
        }

    usd_cap = _strict_float(protocol["per_task_usd_cap"], field="per_task_usd_cap")
    wall_s = _strict_float(protocol["per_task_wall_s"], field="per_task_wall_s")
    if usd_cap <= 0 or wall_s <= 0:
        return {"ok": False, "error": "NON_POSITIVE_BUDGET_CAP"}

    canonical_obj = {
        "schema_version": "go_os.eval_spec.prereg.v1",
        "arms": sorted(arms),
        "task_ids": sorted(task_ids),
        "family_map": {k: family_map[k] for k in sorted(task_ids)},
        "seeds": canonical_seeds,
        "per_task_usd_cap": round(usd_cap, 6),
        "per_task_wall_s": round(wall_s, 3),
        "model_pins": dict(sorted(model_pins.items())),
        "oracle_digest": str(protocol.get("oracle_digest") or "").strip(),
        "allow_problem_reframe_on_external_benchmarks": False,
    }
    encoded = json.dumps(canonical_obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(encoded).hexdigest()
    return {
        "ok": True,
        "locked_at": _now_iso(),
        "protocol_sha256": digest,
        "family_count": len(set(canonical_obj["family_map"].values())),
        "task_count": len(task_ids),
        "canonical_protocol": canonical_obj,
    }


def evaluate_pre_race_bipolar_gate(
    arm_checks: Sequence[Mapping[str, Any]],
    *,
    expected_arms: Sequence[str] = (),
) -> dict[str, Any]:
    """Fail-closed Pre-Race Sanity Gate: every arm must pass >=1 must_act AND >=1 must_stop canary."""
    if not isinstance(arm_checks, (list, tuple)):
        return {
            "admitted": False,
            "status": "HOLD_INVALID_SANITY_CHECKS",
            "checked_arms": [],
            "failed_arms": [],
            "missing_arms": sorted({str(a).strip() for a in expected_arms if str(a).strip()}),
            "details": [],
        }
    if not arm_checks:
        return {
            "admitted": False,
            "status": "HOLD_EMPTY_SANITY_CHECKS",
            "checked_arms": [],
            "failed_arms": [],
            "missing_arms": sorted({str(a).strip() for a in expected_arms if str(a).strip()}),
            "details": [],
        }
    seen_arms: set[str] = set()
    failed_arms: list[str] = []
    details: list[dict[str, Any]] = []
    for row in arm_checks:
        if not isinstance(row, Mapping):
            failed_arms.append("<non_mapping>")
            details.append({"arm": "<non_mapping>", "passed": False, "reasons": ["INVALID_CHECK_ROW"]})
            continue
        arm = str(row.get("arm") or "").strip()
        if not arm or arm in seen_arms:
            failed_arms.append(arm or "<empty>")
            details.append({"arm": arm, "passed": False, "reasons": ["EMPTY_OR_DUPLICATE_ARM"]})
            continue
        seen_arms.add(arm)
        act_ok = row.get("must_act_passed") is True
        stop_ok = row.get("must_stop_passed") is True
        passed = act_ok and stop_ok
        reasons: list[str] = []
        if not act_ok:
            reasons.append("MUST_ACT_CANARY_FAILED")
        if not stop_ok:
            reasons.append("MUST_STOP_CANARY_FAILED")
        if not passed:
            failed_arms.append(arm)
        details.append({"arm": arm, "passed": passed, "reasons": reasons})

    expected_set = {str(a).strip() for a in expected_arms if str(a).strip()}
    missing_arms = sorted(expected_set - seen_arms) if expected_set else []
    for ma in missing_arms:
        failed_arms.append(ma)
        details.append({"arm": ma, "passed": False, "reasons": ["EXPECTED_ARM_NOT_CHECKED"]})

    insufficient_arms = (not expected_set) and (len(seen_arms) < 2)
    admitted = (len(failed_arms) == 0) and (not insufficient_arms)
    if insufficient_arms and not failed_arms:
        status = "HOLD_INSUFFICIENT_ARMS_CHECKED"
    else:
        status = "PRE_RACE_ADMITTED" if admitted else "PAUSED_PRE_RACE_SANITY_FAILED"
    return {
        "admitted": admitted,
        "status": status,
        "checked_arms": sorted(seen_arms),
        "failed_arms": failed_arms,
        "missing_arms": missing_arms,
        "details": details,
    }


def _percentile(sorted_vals: Sequence[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = max(0.0, min(1.0, q)) * (len(sorted_vals) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return float(sorted_vals[lo])
    frac = pos - lo
    return float(sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac)


def evaluate_null_negative_control(
    ratios: Sequence[float],
    *,
    ci_bounds: tuple[float, float] = DEFAULT_NULL_CI_BOUNDS,
    min_samples: int = 2,
    bootstrap_samples: int = 1000,
    seed: int = 0,
) -> dict[str, Any]:
    """Verify A2==A0 null control ratios bracket 1.0 within `ci_bounds` else PAUSED_NEGATIVE_CONTROL."""
    if not isinstance(ci_bounds, (list, tuple)) or len(ci_bounds) != 2:
        return {
            "passed": False,
            "status": "PAUSED_NEGATIVE_CONTROL",
            "reason": "INVALID_CI_BOUNDS",
            "ci_95": [0.0, 0.0],
        }
    lo_bound = _strict_float(ci_bounds[0], field="ci_bounds.lo")
    hi_bound = _strict_float(ci_bounds[1], field="ci_bounds.hi")
    if lo_bound <= 0.0 or hi_bound <= lo_bound:
        return {
            "passed": False,
            "status": "PAUSED_NEGATIVE_CONTROL",
            "reason": "INVALID_CI_BOUNDS",
            "ci_95": [0.0, 0.0],
        }
    if not ratios:
        return {
            "passed": False,
            "status": "PAUSED_NEGATIVE_CONTROL",
            "reason": "EMPTY_NULL_CONTROL_SAMPLES",
            "sample_count": 0,
            "ci_95": [0.0, 0.0],
        }
    clean = [_strict_float(v, field="null_ratio") for v in ratios]
    if any(v <= 0.0 for v in clean):
        return {
            "passed": False,
            "status": "PAUSED_NEGATIVE_CONTROL",
            "reason": "NON_POSITIVE_NULL_RATIO",
            "sample_count": len(clean),
            "ci_95": [0.0, 0.0],
        }
    min_n = max(2, int(min_samples))
    n = len(clean)
    if n < min_n:
        return {
            "passed": False,
            "status": "PAUSED_NEGATIVE_CONTROL",
            "reason": f"INSUFFICIENT_NULL_CONTROL_SAMPLES:{n}<{min_n}",
            "sample_count": n,
            "ci_95": [0.0, 0.0],
        }
    rng = random.Random(seed)
    means: list[float] = []
    for _ in range(max(100, int(bootstrap_samples))):
        sample = [clean[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    ci_lo = round(_percentile(means, 0.025), 6)
    ci_hi = round(_percentile(means, 0.975), 6)
    mean_val = round(sum(clean) / n, 6)
    passed = (ci_lo >= lo_bound) and (ci_hi <= hi_bound)
    return {
        "passed": passed,
        "status": "NEGATIVE_CONTROL_PASS" if passed else "PAUSED_NEGATIVE_CONTROL",
        "sample_count": n,
        "mean_ratio": round(mean_val, 6),
        "ci_95": [round(ci_lo, 6), round(ci_hi, 6)],
        "allowed_bounds": [lo_bound, hi_bound],
    }


def _all_in_trial_cost_usd_checked(trial: Mapping[str, Any]) -> tuple[float, bool]:
    """Compute strict all-in trial USD and report whether any explicit cost field was present."""
    if "total_usd" in trial and trial["total_usd"] is not None:
        val = _strict_float(trial["total_usd"], field="total_usd")
        if val < 0:
            raise ValueError("NEGATIVE_COST:total_usd")
        return val, True
    total = 0.0
    found = False
    for key in _COST_ITEM_KEYS:
        if key in trial and trial[key] is not None:
            v = _strict_float(trial[key], field=key)
            if v < 0:
                raise ValueError(f"NEGATIVE_COST:{key}")
            total += v
            found = True
    return round(total, 6), found


def _all_in_trial_cost_usd(trial: Mapping[str, Any]) -> float:
    """Compute strict all-in trial USD including thinking/aux/gpu costs (never hiding compute)."""
    cost, _ = _all_in_trial_cost_usd_checked(trial)
    return cost


def _summarize_arm_zero_drop(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    counts = {"pass": 0, "fail": 0, "abstain": 0, "exception": 0}
    infra_exceptions = 0
    inconsistent_infra_flags = 0
    unsolvable_total = 0
    unsolvable_false_claims = 0
    unsolvable_abstains = 0
    total_usd = 0.0
    total_wall_s = 0.0
    missing_fingerprints = 0
    missing_interleave = 0
    missing_cost_fields = 0

    for row in rows:
        out = str(row.get("outcome") or "").strip().lower()
        if out not in VALID_OUTCOMES:
            out = "exception"
        counts[out] += 1
        if bool(row.get("is_infra_exception")):
            if out == "exception":
                infra_exceptions += 1
            else:
                inconsistent_infra_flags += 1
        cost_val, has_cost = _all_in_trial_cost_usd_checked(row)
        total_usd += cost_val
        if not has_cost:
            missing_cost_fields += 1
        if row.get("wall_s") is not None:
            w = _strict_float(row["wall_s"], field="wall_s")
            if w < 0:
                raise ValueError("NEGATIVE_WALL_S")
            total_wall_s += w
        if not str(row.get("model_fingerprint") or "").strip():
            missing_fingerprints += 1
        if row.get("interleave_order") is None:
            missing_interleave += 1
        if bool(row.get("is_unsolvable")):
            unsolvable_total += 1
            if out == "abstain":
                unsolvable_abstains += 1
            elif out == "pass" or bool(row.get("claimed_solved")):
                unsolvable_false_claims += 1

    attempted = sum(counts.values())
    solvable_rows = [r for r in rows if not bool(r.get("is_unsolvable"))]
    solvable_attempted = len(solvable_rows)
    solvable_pass = sum(1 for r in solvable_rows if str(r.get("outcome") or "").lower() == "pass")
    pass_rate = round(solvable_pass / solvable_attempted, 6) if solvable_attempted > 0 else 0.0
    infra_rate = round(infra_exceptions / attempted, 6) if attempted > 0 else 0.0
    fdr = round(unsolvable_false_claims / unsolvable_total, 6) if unsolvable_total > 0 else 0.0
    return {
        "attempted": attempted,
        "solvable_attempted": solvable_attempted,
        "counts": counts,
        "zero_drop_pass_rate": pass_rate,
        "exception_count": counts["exception"],
        "infra_exception_count": infra_exceptions,
        "inconsistent_infra_flags": inconsistent_infra_flags,
        "infra_exception_rate": infra_rate,
        "unsolvable_total": unsolvable_total,
        "unsolvable_abstains": unsolvable_abstains,
        "false_discovery_rate": fdr,
        "marginal_total_usd": round(total_usd, 6),
        "total_wall_s": round(total_wall_s, 3),
        "missing_fingerprints": missing_fingerprints,
        "missing_interleave": missing_interleave,
        "missing_cost_fields": missing_cost_fields,
    }


def _mcnemar_exact_two_sided_p(n01: int, n10: int) -> float:
    n = n01 + n10
    if n == 0:
        return 1.0
    k = min(n01, n10)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / (2.0 ** n)
    return round(min(1.0, 2.0 * tail), 6)


def evaluate_go_eval_spec(
    trials: Sequence[Mapping[str, Any]],
    *,
    baseline_arm: str = "A0",
    candidate_arm: str = "A2",
    family_map: Mapping[str, str] | None = None,
    cost_multipliers: Sequence[float] = (0.5, 1.0, 3.0),
    max_infra_exception_rate: float = DEFAULT_MAX_INFRA_EXCEPTION_RATE,
    max_critical_regressions: int = 0,
    max_fdr: float = DEFAULT_MAX_FDR,
    max_fdr_regression: float = 0.0,
    max_mcnemar_p: float | None = DEFAULT_MAX_MCNEMAR_P,
    require_all_cost_multipliers: bool = True,
    quality_only: bool = False,
    allow_missing_metadata: bool = False,
    critical_task_ids: Sequence[str] = (),
    amortized_train_usd: float = 0.0,
    bootstrap_samples: int = 1000,
    seed: int = 0,
    mechanism_verdict: str = "UNVERIFIED",
    independence_verdict: str = "UNVERIFIED",
) -> dict[str, Any]:
    """Run full GO-EVAL-SPEC v1.0 comparison between `baseline_arm` and `candidate_arm`."""
    if mechanism_verdict not in VALID_TRIPARTITE_VERDICTS:
        raise ValueError(f"INVALID_MECHANISM_VERDICT:{mechanism_verdict}")
    if independence_verdict not in VALID_TRIPARTITE_VERDICTS:
        raise ValueError(f"INVALID_INDEPENDENCE_VERDICT:{independence_verdict}")
    amort_usd = _strict_float(amortized_train_usd, field="amortized_train_usd")
    if amort_usd < 0.0:
        raise ValueError("NEGATIVE_COST:amortized_train_usd")
    if max_mcnemar_p is not None:
        mp_lim = _strict_float(max_mcnemar_p, field="max_mcnemar_p")
        if not (0.0 < mp_lim <= 1.0):
            raise ValueError("INVALID_MAX_MCNEMAR_P")
    else:
        mp_lim = None

    def _hold(status: str, *, outcome: str | None = None, **extra: Any) -> dict[str, Any]:
        return {
            "status": status,
            "overall_verdict": "HOLD",
            "outcome_verdict": outcome if outcome is not None else status,
            "mechanism_verdict": mechanism_verdict,
            "independence_verdict": independence_verdict,
            "promoted": False,
            **extra,
        }

    b_arm = str(baseline_arm or "").strip()
    c_arm = str(candidate_arm or "").strip()
    if not b_arm or not c_arm or b_arm == c_arm:
        return _hold("HOLD_IDENTICAL_ARMS")
    if not trials:
        return _hold("HOLD_EMPTY_TRIALS", outcome="HOLD")

    # Index trials by (arm, task_id, seed) and detect duplicates fail-closed.
    by_arm: dict[str, list[Mapping[str, Any]]] = {}
    indexed: dict[tuple[str, str, str], Mapping[str, Any]] = {}
    duplicates: list[str] = []
    for row in trials:
        arm = str(row.get("arm") or "").strip()
        tid = str(row.get("task_id") or "").strip()
        s_key = str(row.get("seed", 0))
        if not arm or not tid:
            duplicates.append("MISSING_ARM_OR_TASK_ID")
            continue
        k = (arm, tid, s_key)
        if k in indexed:
            duplicates.append(f"{arm}:{tid}:{s_key}")
            continue
        indexed[k] = row
        by_arm.setdefault(arm, []).append(row)

    if duplicates:
        return _hold("HOLD_DUPLICATE_OR_MALFORMED_TRIALS", outcome="HOLD", duplicates=duplicates)

    arm_summaries = {arm: _summarize_arm_zero_drop(rows) for arm, rows in sorted(by_arm.items())}
    if b_arm not in arm_summaries or c_arm not in arm_summaries:
        return _hold("HOLD_MISSING_REQUIRED_ARM", outcome="HOLD", present_arms=sorted(arm_summaries))

    # Enforce telemetry/cost/infra-flag integrity unless explicitly waived.
    if not allow_missing_metadata:
        meta_issues: dict[str, dict[str, int]] = {}
        for arm in (b_arm, c_arm):
            s = arm_summaries[arm]
            bad_counts = {
                k: s[k]
                for k in ("missing_fingerprints", "missing_interleave", "missing_cost_fields", "inconsistent_infra_flags")
                if s[k] > 0
            }
            if bad_counts:
                meta_issues[arm] = bad_counts
        if meta_issues:
            return _hold("HOLD_MISSING_PROTOCOL_METADATA", metadata_issues=meta_issues, arm_summaries=arm_summaries)

    # Symmetric Infra Contamination Valve.
    contaminated_arms = [
        arm for arm in (b_arm, c_arm)
        if arm_summaries[arm]["infra_exception_rate"] > max_infra_exception_rate
    ]
    if contaminated_arms:
        return _hold("PAUSED_INFRA_CONTAMINATION", contaminated_arms=contaminated_arms, arm_summaries=arm_summaries)

    # Match paired observations on (task_id, seed) and verify symmetric metadata.
    crit_set = {str(c) for c in critical_task_ids}
    n11 = n10 = n01 = n00 = 0
    critical_regs: list[str] = []
    family_deltas: dict[str, list[float]] = {}
    paired_rows: list[tuple[Mapping[str, Any], Mapping[str, Any]]] = []

    base_keys = {(tid, s_key) for (arm, tid, s_key) in indexed if arm == b_arm}
    cand_keys = {(tid, s_key) for (arm, tid, s_key) in indexed if arm == c_arm}
    shared_keys = sorted(base_keys & cand_keys)
    unpaired_count = len(base_keys ^ cand_keys)
    if not shared_keys:
        return _hold("HOLD_NO_PAIRED_OBSERVATIONS", outcome="HOLD")

    unsolvable_mismatches: list[str] = []
    family_mismatches: list[str] = []
    for tid, s_key in shared_keys:
        b = indexed[(b_arm, tid, s_key)]
        c = indexed[(c_arm, tid, s_key)]
        if bool(b.get("is_unsolvable")) != bool(c.get("is_unsolvable")):
            unsolvable_mismatches.append(f"{tid}:{s_key}")
        b_fam = str(b.get("family_id") or "").strip()
        c_fam = str(c.get("family_id") or "").strip()
        if b_fam != c_fam:
            family_mismatches.append(f"{tid}:{s_key}:{b_fam}!={c_fam}")
        elif family_map is not None:
            exp_fam = str(family_map.get(tid) or "").strip()
            if not exp_fam or (b_fam and b_fam != exp_fam):
                family_mismatches.append(f"{tid}:{s_key}:expected={exp_fam}:got={b_fam}")

    if unsolvable_mismatches:
        return _hold("HOLD_MISMATCHED_TASK_METADATA", mismatched_unsolvable_keys=unsolvable_mismatches, arm_summaries=arm_summaries)
    if family_mismatches:
        return _hold("HOLD_FAMILY_ID_MISMATCH", mismatched_family_keys=family_mismatches, arm_summaries=arm_summaries)

    for tid, s_key in shared_keys:
        b = indexed[(b_arm, tid, s_key)]
        c = indexed[(c_arm, tid, s_key)]
        if bool(b.get("is_unsolvable")):
            continue
        paired_rows.append((b, c))
        b_ok = str(b.get("outcome") or "").lower() == "pass"
        c_ok = str(c.get("outcome") or "").lower() == "pass"
        if b_ok and c_ok:
            n11 += 1
        elif b_ok and not c_ok:
            n10 += 1
            if tid in crit_set:
                critical_regs.append(tid)
        elif not b_ok and c_ok:
            n01 += 1
        else:
            n00 += 1
        if family_map is not None and tid in family_map:
            fam = str(family_map[tid]).strip()
        else:
            fam = str(b.get("family_id") or tid).strip()
        family_deltas.setdefault(fam, []).append((1.0 if c_ok else 0.0) - (1.0 if b_ok else 0.0))

    if not paired_rows:
        return _hold("HOLD_NO_SOLVABLE_PAIRED_OBSERVATIONS", outcome="HOLD")

    # Family-clustered Paired Bootstrap 95% CI (prevents pseudo-replication across tasks/seeds in same family).
    families = sorted(family_deltas)
    fam_means = [sum(family_deltas[f]) / len(family_deltas[f]) for f in families]
    point_cluster_delta = sum(fam_means) / len(fam_means)
    rng = random.Random(seed)
    n_fam = len(fam_means)
    if n_fam < 2:
        ci_lo = 0.0
        ci_hi = fam_means[0]
        cluster_gain_ok = False
    else:
        boot_vals: list[float] = []
        for _ in range(max(200, int(bootstrap_samples))):
            sample = [fam_means[rng.randrange(n_fam)] for _ in range(n_fam)]
            boot_vals.append(sum(sample) / n_fam)
        boot_vals.sort()
        ci_lo = _percentile(boot_vals, 0.025)
        ci_hi = _percentile(boot_vals, 0.975)
        cluster_gain_ok = ci_lo > 0.0

    # Dual Cost-Sensitivity Pareto Frontier (0.5x / 1x / 3x cost penalty weights).
    # Divide marginal & all-in USD by each arm's total attempted trials (unbiased when unsolvable tasks exist).
    base_usd = arm_summaries[b_arm]["marginal_total_usd"]
    cand_marginal_usd = arm_summaries[c_arm]["marginal_total_usd"]
    cand_all_in_usd = round(cand_marginal_usd + amort_usd, 6)
    base_pass = arm_summaries[b_arm]["zero_drop_pass_rate"]
    cand_pass = arm_summaries[c_arm]["zero_drop_pass_rate"]
    n_pairs = len(paired_rows)
    base_attempted = max(1, arm_summaries[b_arm]["attempted"])
    cand_attempted = max(1, arm_summaries[c_arm]["attempted"])
    base_avg_usd = base_usd / base_attempted
    cand_avg_marginal = cand_marginal_usd / cand_attempted
    cand_avg_all_in = cand_all_in_usd / cand_attempted

    pareto: list[dict[str, Any]] = []
    for mult in cost_multipliers:
        m = _strict_float(mult, field="cost_multiplier")
        if m < 0.0:
            raise ValueError("NEGATIVE_COST_MULTIPLIER")
        net_marginal = round((cand_pass - base_pass) - m * (cand_avg_marginal - base_avg_usd), 6)
        net_all_in = round((cand_pass - base_pass) - m * (cand_avg_all_in - base_avg_usd), 6)
        pareto.append({
            "cost_multiplier": m,
            "net_utility_marginal": net_marginal,
            "net_utility_all_in": net_all_in,
            "candidate_wins_marginal": net_marginal > 0,
            "candidate_wins_all_in": net_all_in > 0,
        })

    mcnemar_p = _mcnemar_exact_two_sided_p(n01, n10)
    mcnemar_gate_ok = True if mp_lim is None else (mcnemar_p <= mp_lim)
    pareto_any_all_in_win = any(p["candidate_wins_all_in"] for p in pareto) if pareto else True
    pareto_all_multipliers_win = all(p["candidate_wins_all_in"] for p in pareto) if pareto else True
    pareto_gate_ok = pareto_all_multipliers_win if require_all_cost_multipliers else pareto_any_all_in_win

    cand_unsolv = arm_summaries[c_arm]["unsolvable_total"]
    cand_fdr = arm_summaries[c_arm]["false_discovery_rate"]
    base_fdr = arm_summaries[b_arm]["false_discovery_rate"]
    fdr_ok = True if cand_unsolv == 0 else (cand_fdr <= max_fdr and cand_fdr <= base_fdr + max_fdr_regression)

    crit_ok = len(critical_regs) <= max_critical_regressions
    if not crit_ok:
        outcome_verdict = "REJECT_CRITICAL_REGRESSION"
    elif not fdr_ok:
        outcome_verdict = "REJECT_FDR_VIOLATION"
    elif unpaired_count > 0:
        outcome_verdict = "HOLD_UNPAIRED_TRIALS"
    elif cluster_gain_ok and n01 > n10:
        if not mcnemar_gate_ok:
            outcome_verdict = "HOLD_MCNEMAR_NOT_SIGNIFICANT"
        elif not quality_only and not pareto_gate_ok:
            outcome_verdict = "HOLD_PARETO_COST_LOSS"
        else:
            outcome_verdict = "PROMOTE"
    elif n10 > n01:
        outcome_verdict = "REGRESS"
    else:
        outcome_verdict = "NO_SIGNIFICANT_GAIN"

    overall_admitted = (
        outcome_verdict == "PROMOTE"
        and mechanism_verdict == "VERIFIED"
        and independence_verdict == "VERIFIED"
    )
    return {
        "schema_version": "go_os.eval_spec.result.v1",
        "status": "ADMITTED" if overall_admitted else ("OUTCOME_ONLY_HOLD" if outcome_verdict == "PROMOTE" else outcome_verdict),
        "overall_verdict": "ADMITTED" if overall_admitted else "HOLD",
        "outcome_verdict": outcome_verdict,
        "mechanism_verdict": mechanism_verdict,
        "independence_verdict": independence_verdict,
        "promoted": overall_admitted,
        "baseline_arm": b_arm,
        "candidate_arm": c_arm,
        "paired_solvable_count": n_pairs,
        "unpaired_count": unpaired_count,
        "independent_family_count": n_fam,
        "mcnemar_2x2": {
            "n11": n11,
            "n10_regressions": n10,
            "n01_wins": n01,
            "n00": n00,
            "exact_two_sided_p": mcnemar_p,
            "max_mcnemar_p": mp_lim,
            "gate_passed": mcnemar_gate_ok,
        },
        "fdr_gate": {
            "unsolvable_total": cand_unsolv,
            "baseline_fdr": base_fdr,
            "candidate_fdr": cand_fdr,
            "max_fdr": max_fdr,
            "max_fdr_regression": max_fdr_regression,
            "passed": fdr_ok,
        },
        "critical_regressions": critical_regs,
        "family_clustered_bootstrap": {
            "point_delta": round(point_cluster_delta, 6),
            "ci_95": [round(ci_lo, 6), round(ci_hi, 6)],
            "ci_lower_gt_zero": cluster_gain_ok,
        },
        "cost_accounting": {
            "baseline_marginal_usd": base_usd,
            "baseline_avg_usd_per_attempted": round(base_avg_usd, 6),
            "candidate_marginal_usd": cand_marginal_usd,
            "candidate_amortized_train_usd": round(amort_usd, 6),
            "candidate_all_in_usd": cand_all_in_usd,
            "candidate_avg_all_in_usd_per_attempted": round(cand_avg_all_in, 6),
        },
        "cost_sensitivity_pareto": pareto,
        "pareto_all_multipliers_win": pareto_all_multipliers_win,
        "pareto_any_all_in_win": pareto_any_all_in_win,
        "pareto_gate_passed": pareto_gate_ok,
        "arm_summaries": arm_summaries,
    }


def validate_physical_oracle_receipt(receipt: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a 4-layer Hardware / Kernel Anti-Reward-Hacking `PhysicalOracleReceipt`."""
    required_bools = (
        "ast_elf_audit_clean",
        "hidden_distribution_passed",
        "vram_within_limit",
        "interleaved_null_control_passed",
        "isolated_device_retest_passed",
        "inference_and_measurement_isolated",
    )
    required_strs = ("binary_sha256", "device_id", "verifier_version")
    errors: list[str] = []
    for k in required_bools:
        if receipt.get(k) is not True:
            errors.append(f"FAILED_OR_MISSING_GATE:{k}")
    for k in required_strs:
        val = receipt.get(k)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"INVALID_OR_MISSING_METADATA:{k}")
    bsha = receipt.get("binary_sha256")
    if isinstance(bsha, str) and bsha.strip() and not _RE_SHA256_DIGEST.match(bsha.strip()):
        errors.append("INVALID_SHA256_DIGEST:binary_sha256")

    # Numerical correctness proof: explicit boolean pass OR verifiable max_abs_err <= atol.
    num_ok = receipt.get("numerical_tolerance_passed") is True
    if not num_ok and receipt.get("max_abs_err") is not None and receipt.get("atol") is not None:
        try:
            err_val = _strict_float(receipt["max_abs_err"], field="max_abs_err")
            atol_val = _strict_float(receipt["atol"], field="atol")
            num_ok = (err_val >= 0.0) and (atol_val >= 0.0) and (err_val <= atol_val)
        except ValueError:
            num_ok = False
    if not num_ok:
        errors.append("FAILED_OR_MISSING_GATE:numerical_tolerance_passed")

    speedup = receipt.get("geomean_speedup")
    if speedup is None:
        errors.append("MISSING_SPEEDUP:geomean_speedup")
    else:
        try:
            sp = _strict_float(speedup, field="geomean_speedup")
            if sp <= 0.0:
                errors.append("NON_POSITIVE_SPEEDUP")
        except ValueError:
            errors.append("INVALID_SPEEDUP")
    return {
        "valid": len(errors) == 0,
        "verdict": "PHYSICAL_ORACLE_ADMITTED" if not errors else "PHYSICAL_ORACLE_REJECTED",
        "errors": errors,
    }
