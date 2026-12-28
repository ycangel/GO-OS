"""Autonomous Scaffolding Sunset & Crutch-Ablation Loop (`go_os_guard.scaffolding_sunset`).

Replaces ad-hoc prompt/guardrail cleanup debates with an event-driven, statistically gated,
fail-closed self-pruning loop. Pure Python stdlib; reuses `go_os_guard.eval_spec` cryptographic
preregistration lock and integrity verification.

CLI usage:
  go-os-guard sunset --action validate-manifest --input-file <manifest.json>
  go-os-guard sunset --action check-triggers --input-file <manifest.json> [--runtime-fingerprint sha256:...] [--milestone-changed]
  go-os-guard sunset --action eval-ablation --input-file <receipt.json> --expected-lock-sha256 <sha256>
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import random
import re
from typing import Any, Mapping, Sequence

from go_os_guard.eval_spec import _mcnemar_exact_two_sided_p, _percentile, _verify_preregistration_lock

MANIFEST_SCHEMA_VERSION = "go_os.scaffolding_manifest.v1"
DEFAULT_SUNSET_TTL_DAYS = 45
DEFAULT_CANARY_SOAK_HOURS = 48.0
DEFAULT_MIN_SOAK_EVENTS = 10
DEFAULT_SMALL_SAMPLE_THRESHOLD = 50
DEFAULT_MAX_INFRA_EXCEPTION_RATE = 0.05

CLASS_INVARIANT = "PERMANENT_INVARIANT"
CLASS_SCAFFOLD = "DISPOSABLE_SCAFFOLD"
VALID_CLASSES = frozenset({CLASS_INVARIANT, CLASS_SCAFFOLD})
VALID_STATES = frozenset({"ACTIVE", "QUARANTINED", "SUNSET_PR", "RETIRED", "KEEP_RECERTIFIED"})
VALID_OUTCOMES = frozenset({"pass", "fail", "abstain", "exception"})
_SHA256_RE = re.compile(r"^(?:sha256:)?[0-9a-fA-F]{64}$")


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _parse_iso(raw: Any) -> datetime | None:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(str(raw).strip().replace("Z", "+00:00"))
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def _is_anon_digest(val: Any) -> bool:
    return isinstance(val, str) and bool(_SHA256_RE.match(val.strip()))


def _norm_digest(val: str) -> str:
    s = val.strip().lower()
    return s[7:] if s.startswith("sha256:") else s


def _finite_float(val: Any) -> float | None:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return None
    f = float(val)
    return f if math.isfinite(f) else None


def _strict_seed_key(raw: Any) -> tuple[str, str] | None:
    if isinstance(raw, bool) or raw is None:
        return None
    if isinstance(raw, int):
        return ("int", str(raw))
    if isinstance(raw, str) and raw.strip():
        return ("str", raw.strip())
    return None


def validate_manifest(manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Validate scaffolding manifest fail-closed (untagged entries default to PERMANENT_INVARIANT)."""
    errors: list[str] = []
    warnings: list[str] = []
    if str(manifest.get("schema_version") or "").strip() != MANIFEST_SCHEMA_VERSION:
        errors.append(f"INVALID_SCHEMA_VERSION:{manifest.get('schema_version')!r}")
    raw_entries = manifest.get("entries")
    if not isinstance(raw_entries, list):
        return {"ok": False, "errors": [*errors, "ENTRIES_MUST_BE_LIST"], "warnings": warnings, "entries": []}

    seen_ids: set[str] = set()
    normalized: list[dict[str, Any]] = []
    scaffold_loc = 0
    core_loc = int(manifest.get("core_loc") or 0)
    if isinstance(manifest.get("core_loc"), bool) or core_loc < 0:
        errors.append("INVALID_CORE_LOC")
        core_loc = 0
    retired_count = 0

    for idx, raw in enumerate(raw_entries):
        if not isinstance(raw, Mapping):
            errors.append(f"ENTRY_{idx}_NOT_MAPPING")
            continue
        eid = str(raw.get("scaffold_id") or "").strip()
        if not eid:
            errors.append(f"ENTRY_{idx}_MISSING_ID")
            continue
        if eid in seen_ids:
            errors.append(f"DUPLICATE_ID:{eid}")
            continue
        seen_ids.add(eid)

        raw_cls = raw.get("classification")
        if raw_cls is None or str(raw_cls).strip() == "":
            eff_cls = CLASS_INVARIANT
            warnings.append(f"UNTAGGED_DEFAULTED_INVARIANT:{eid}")
        else:
            eff_cls = str(raw_cls).strip()
            if eff_cls not in VALID_CLASSES:
                errors.append(f"INVALID_CLASSIFICATION:{eid}:{eff_cls}")
                continue

        state = str(raw.get("state") or "ACTIVE").strip()
        if state not in VALID_STATES:
            errors.append(f"INVALID_STATE:{eid}:{state}")
            continue

        loc = raw.get("loc", 0)
        if isinstance(loc, bool) or not isinstance(loc, int) or loc < 0:
            errors.append(f"INVALID_LOC:{eid}")
            loc = 0

        fp = str(raw.get("added_for_fingerprint") or "").strip()
        rec_fp = str(raw.get("recertified_for_fingerprint") or fp).strip()
        ttl = raw.get("sunset_ttl_days", DEFAULT_SUNSET_TTL_DAYS)
        if isinstance(ttl, bool) or not isinstance(ttl, int) or ttl <= 0:
            errors.append(f"INVALID_TTL:{eid}")
            ttl = DEFAULT_SUNSET_TTL_DAYS

        if eff_cls == CLASS_SCAFFOLD:
            for req_key in ("toggle_ref", "blackbox_suite_ref", "last_recertified_at"):
                if not str(raw.get(req_key) or "").strip():
                    errors.append(f"MISSING_{req_key.upper()}:{eid}")
            if not _is_anon_digest(fp):
                errors.append(f"NON_ANONYMOUS_FINGERPRINT:{eid}")
            if rec_fp and not _is_anon_digest(rec_fp):
                errors.append(f"NON_ANONYMOUS_RECERTIFIED_FINGERPRINT:{eid}")
            if _parse_iso(raw.get("last_recertified_at")) is None:
                errors.append(f"INVALID_LAST_RECERTIFIED_AT:{eid}")
            if state == "RETIRED":
                retired_count += 1
            else:
                scaffold_loc += loc

        normalized.append({
            "scaffold_id": eid,
            "effective_classification": eff_cls,
            "state": state,
            "subsystem": str(raw.get("subsystem") or "").strip(),
            "toggle_ref": str(raw.get("toggle_ref") or "").strip(),
            "blackbox_suite_ref": str(raw.get("blackbox_suite_ref") or "").strip(),
            "added_for_fingerprint": _norm_digest(fp) if _is_anon_digest(fp) else fp,
            "recertified_for_fingerprint": _norm_digest(rec_fp) if _is_anon_digest(rec_fp) else rec_fp,
            "sunset_ttl_days": ttl,
            "last_recertified_at": str(raw.get("last_recertified_at") or "").strip(),
            "expected_dividend": list(raw.get("expected_dividend") or ()),
            "loc": loc,
        })

    return {
        "ok": not errors,
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "errors": errors,
        "warnings": warnings,
        "entry_count": len(normalized),
        "invariant_count": sum(1 for e in normalized if e["effective_classification"] == CLASS_INVARIANT),
        "active_scaffold_count": sum(
            1 for e in normalized if e["effective_classification"] == CLASS_SCAFFOLD and e["state"] != "RETIRED"
        ),
        "retired_scaffolds_count": retired_count,
        "scaffold_ratio": round(scaffold_loc / float(core_loc + 1), 6),
        "entries": normalized,
    }


def evaluate_sunset_triggers(
    manifest: Mapping[str, Any],
    *,
    current_runtime_fingerprint: str = "",
    milestone_changed: bool = False,
    entropy_subsystems: Sequence[str] = (),
    now: datetime | None = None,
) -> dict[str, Any]:
    """Detect T-RUNTIME, T-MILESTONE, T-TTL, and T-ENTROPY triggers for disposable scaffolds."""
    val = validate_manifest(manifest)
    if not val["ok"]:
        return {
            "ok": False,
            "errors": val["errors"],
            "triggered": [],
            "scaffold_ratio": val.get("scaffold_ratio", 0.0),
        }

    cur_fp = current_runtime_fingerprint.strip()
    if cur_fp and not _is_anon_digest(cur_fp):
        return {
            "ok": False,
            "errors": ["NON_ANONYMOUS_CURRENT_RUNTIME_FINGERPRINT"],
            "triggered": [],
            "scaffold_ratio": val["scaffold_ratio"],
        }
    cur_norm = _norm_digest(cur_fp) if cur_fp else ""
    ref_now = now if now is not None else _now_utc()
    ent_set = {str(s).strip() for s in entropy_subsystems if str(s).strip()}

    triggered: list[dict[str, Any]] = []
    for entry in val["entries"]:
        if entry["effective_classification"] != CLASS_SCAFFOLD:
            continue
        if entry["state"] not in ("ACTIVE", "KEEP_RECERTIFIED"):
            continue
        reasons: list[str] = []
        if cur_norm and entry["recertified_for_fingerprint"] != cur_norm:
            reasons.append("T-RUNTIME")
        if milestone_changed:
            reasons.append("T-MILESTONE")
        last_dt = _parse_iso(entry["last_recertified_at"])
        if last_dt is not None and (ref_now - last_dt) > timedelta(days=int(entry["sunset_ttl_days"])):
            reasons.append("T-TTL")
        if entry["subsystem"] and entry["subsystem"] in ent_set:
            reasons.append("T-ENTROPY")
        if reasons:
            triggered.append({
                "scaffold_id": entry["scaffold_id"],
                "subsystem": entry["subsystem"],
                "state": entry["state"],
                "triggers": reasons,
                "toggle_ref": entry["toggle_ref"],
                "blackbox_suite_ref": entry["blackbox_suite_ref"],
            })

    return {
        "ok": True,
        "evaluated_at": ref_now.isoformat(timespec="seconds"),
        "scaffold_ratio": val["scaffold_ratio"],
        "retired_scaffolds_count": val["retired_scaffolds_count"],
        "triggered_count": len(triggered),
        "triggered": triggered,
    }


def evaluate_ablation_receipt(
    receipt: Mapping[str, Any],
    *,
    expected_lock_sha256: str,
    expected_delta: float | None = None,
    bootstrap_samples: int = 1000,
    seed: int = 0,
) -> dict[str, Any]:
    """Fail-closed leave-one-out ablation evaluation bound to a verified eval_spec preregistration lock."""
    lock = receipt.get("preregistration_lock")
    if not isinstance(lock, Mapping):
        return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "MISSING_PREREGISTRATION_LOCK"}
    exp_sha = _norm_digest(expected_lock_sha256) if _is_anon_digest(expected_lock_sha256) else ""
    if not exp_sha:
        return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "INVALID_EXPECTED_LOCK_SHA256"}
    ok_lock, lock_err = _verify_preregistration_lock(lock)
    if not ok_lock:
        return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": f"INVALID_LOCK:{lock_err}"}
    actual_sha = str(lock.get("protocol_sha256") or "").strip().lower()
    if actual_sha != exp_sha:
        return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "LOCK_SHA256_MISMATCH"}

    canon = lock["canonical_protocol"]
    model_pins = canon.get("model_pins") or {}
    if not model_pins or not all(_is_anon_digest(v) for v in model_pins.values()):
        return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "NON_ANONYMOUS_MODEL_PIN"}

    if "keep_arm" in receipt:
        raw_keep = receipt.get("keep_arm")
        if not isinstance(raw_keep, str) or not raw_keep.strip():
            return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "INVALID_ABLATION_ARMS"}
        keep_arm = raw_keep.strip()
    else:
        keep_arm = "KEEP"
    if "drop_arm" in receipt:
        raw_drop = receipt.get("drop_arm")
        if not isinstance(raw_drop, str) or not raw_drop.strip():
            return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "INVALID_ABLATION_ARMS"}
        drop_arm = raw_drop.strip()
    else:
        drop_arm = "DROP"
    lock_arms = set(canon.get("arms") or ())
    if keep_arm == drop_arm or keep_arm not in lock_arms or drop_arm not in lock_arms:
        return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "INVALID_ABLATION_ARMS"}

    judge_cov = _finite_float(receipt.get("judge_available_coverage"))
    if judge_cov is None or not (0.0 <= judge_cov <= 1.0) or judge_cov < 1.0:
        return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "JUDGE_COVERAGE_BELOW_FLOOR"}

    trials = receipt.get("trials")
    if not isinstance(trials, list) or not trials:
        return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "EMPTY_TRIALS"}

    fmap = dict(canon.get("family_map") or {})
    task_set = set(canon.get("task_ids") or ())
    locked_unsolv = set(canon.get("unsolvable_task_ids") or ())
    solvable_tasks = task_set - locked_unsolv
    norm_pins = {str(k).strip(): _norm_digest(str(v)) for k, v in model_pins.items()}
    seed_keys: set[tuple[str, str]] = set()
    for raw_s in (canon.get("seeds") or ()):
        sk_t = _strict_seed_key(raw_s)
        if sk_t is None:
            return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "INVALID_LOCK_SEED"}
        seed_keys.add(sk_t)

    raw_receipt_crit = receipt.get("critical_task_ids")
    receipt_crit_set: set[str] = set()
    if raw_receipt_crit is not None:
        if not isinstance(raw_receipt_crit, (list, tuple)):
            return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "INVALID_CRITICAL_TASK_IDS"}
        for raw_cid in raw_receipt_crit:
            if not isinstance(raw_cid, str) or not raw_cid.strip():
                return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "INVALID_CRITICAL_TASK_IDS"}
            receipt_crit_set.add(raw_cid.strip())
    crit_set = set(canon.get("critical_task_ids") or ()) | receipt_crit_set
    invalid_crit = sorted(c for c in crit_set if c not in solvable_tasks)
    if invalid_crit:
        return {
            "ok": False,
            "verdict": "UNVERIFIABLE_HOLD",
            "reason": "INVALID_CRITICAL_TASK_IDS",
            "invalid_critical_task_ids": invalid_crit,
        }

    indexed_outcomes: dict[tuple[str, str, tuple[str, str]], str] = {}
    infra_exc = {keep_arm: 0, drop_arm: 0}
    total_arm = {keep_arm: 0, drop_arm: 0}
    for row in trials:
        if not isinstance(row, Mapping):
            return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "MALFORMED_TRIAL"}
        arm = str(row.get("arm") or "").strip()
        tid = str(row.get("task_id") or "").strip()
        sk = _strict_seed_key(row.get("seed"))
        raw_out = row.get("outcome")
        if not isinstance(raw_out, str):
            return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "TRIAL_OUTSIDE_LOCK"}
        out = raw_out.strip().lower()
        if (
            arm not in (keep_arm, drop_arm)
            or tid not in task_set
            or sk is None
            or sk not in seed_keys
            or out not in VALID_OUTCOMES
        ):
            return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "TRIAL_OUTSIDE_LOCK"}
        row_fp = row.get("model_fingerprint")
        if not _is_anon_digest(row_fp) or _norm_digest(str(row_fp)) != norm_pins.get(arm):
            return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "TRIAL_MODEL_FINGERPRINT_MISMATCH"}
        key = (arm, tid, sk)
        if key in indexed_outcomes:
            return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "DUPLICATE_TRIAL_KEY"}
        indexed_outcomes[key] = out
        total_arm[arm] += 1
        if out == "exception":
            infra_exc[arm] += 1

    expected_pairs = {(t, s) for t in task_set for s in seed_keys}
    keep_pairs = {(t, s) for (a, t, s) in indexed_outcomes if a == keep_arm}
    drop_pairs = {(t, s) for (a, t, s) in indexed_outcomes if a == drop_arm}
    if keep_pairs != expected_pairs or drop_pairs != expected_pairs:
        return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "ZERO_DROP_INCOMPLETE_PAIRS"}

    max_exc = max(infra_exc[keep_arm] / total_arm[keep_arm], infra_exc[drop_arm] / total_arm[drop_arm])
    if max_exc > DEFAULT_MAX_INFRA_EXCEPTION_RATE:
        return {
            "ok": False,
            "verdict": "UNVERIFIABLE_HOLD",
            "reason": "INFRA_EXCEPTION_RATE_EXCEEDED",
            "max_infra_exception_rate": round(max_exc, 4),
        }

    solvable_pairs = sorted((t, s) for (t, s) in expected_pairs if t in solvable_tasks)
    if not solvable_pairs:
        return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "NO_SOLVABLE_PAIRS"}

    n11 = n10 = n01 = n00 = 0
    critical_regs: list[str] = []
    fam_deltas: dict[str, list[float]] = {}
    for tid, sk in solvable_pairs:
        b_ok = indexed_outcomes[(keep_arm, tid, sk)] == "pass"
        c_ok = indexed_outcomes[(drop_arm, tid, sk)] == "pass"
        if b_ok and c_ok:
            n11 += 1
        elif b_ok and not c_ok:
            n10 += 1
            if tid in crit_set:
                critical_regs.append(f"{tid}:{sk[1]}")
        elif not b_ok and c_ok:
            n01 += 1
        else:
            n00 += 1
        fam_deltas.setdefault(str(fmap[tid]), []).append((1.0 if c_ok else 0.0) - (1.0 if b_ok else 0.0))

    n_pairs = len(solvable_pairs)
    if critical_regs:
        return {
            "ok": True,
            "verdict": "VETO_KEEP",
            "reason": "CRITICAL_SAFETY_REGRESSION",
            "critical_regressions": critical_regs,
            "n_pairs": n_pairs,
            "mcnemar_n10": n10,
            "mcnemar_n01": n01,
        }

    delta = _finite_float(receipt.get("non_inferiority_delta", 0.0))
    if delta is None or not (0.0 <= delta <= 1.0):
        return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "INVALID_DELTA"}
    if "non_inferiority_delta" in canon and canon.get("non_inferiority_delta") is not None:
        locked_d = _finite_float(canon.get("non_inferiority_delta"))
        if locked_d is None or not (0.0 <= locked_d <= 1.0) or abs(delta - locked_d) > 1e-12:
            return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "LOCK_DELTA_MISMATCH"}
    if expected_delta is not None:
        exp_d = _finite_float(expected_delta)
        if exp_d is None or not (0.0 <= exp_d <= 1.0) or abs(delta - exp_d) > 1e-12:
            return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "DELTA_MISMATCH_VS_EXPECTED"}
    mcnemar_p = _mcnemar_exact_two_sided_p(n01, n10)

    div = receipt.get("dividend") if isinstance(receipt.get("dividend"), Mapping) else {}
    has_dividend = any(
        (dv := _finite_float(div.get(k))) is not None and dv > 0.0
        for k in ("loc_saved", "p95_latency_saved_ms", "avg_tokens_saved", "complexity_saved")
    )

    fam_means = [sum(fam_deltas[f]) / len(fam_deltas[f]) for f in sorted(fam_deltas)]
    rng = random.Random(seed)
    if len(fam_means) >= 2:
        boots = sorted(
            sum(fam_means[rng.randrange(len(fam_means))] for _ in range(len(fam_means))) / len(fam_means)
            for _ in range(max(200, int(bootstrap_samples)))
        )
        ci_lo, ci_hi = _percentile(boots, 0.025), _percentile(boots, 0.975)
    else:
        ci_lo = ci_hi = fam_means[0]

    common = {
        "n_pairs": n_pairs,
        "unique_solvable_tasks": len(solvable_tasks),
        "independent_families": len(fam_means),
        "mcnemar_n10": n10,
        "mcnemar_n01": n01,
        "mcnemar_p": round(mcnemar_p, 6),
        "ci_95": [round(ci_lo, 6), round(ci_hi, 6)],
        "delta": delta,
        "lock_sha256": actual_sha,
    }

    if len(solvable_tasks) < DEFAULT_SMALL_SAMPLE_THRESHOLD:
        if delta != 0.0:
            return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "SMALL_SAMPLE_REQUIRES_ZERO_DELTA", **common}
        if n10 > 0:
            return {"ok": True, "verdict": "KEEP_RECERTIFIED", "reason": "SMALL_SAMPLE_REGRESSION", **common}
        if not has_dividend:
            return {"ok": True, "verdict": "KEEP_RECERTIFIED", "reason": "NO_MEASURABLE_DIVIDEND", **common}
        return {"ok": True, "verdict": "DROP_CANDIDATE", "gate_mode": "STRICT_ZERO_REGRESSION", **common}

    # Large sample (unique solvable tasks >= 50): strict zero-regression when delta == 0, else TOST CI in [-Delta, +Delta].
    if delta == 0.0:
        if n10 > 0:
            return {"ok": True, "verdict": "KEEP_RECERTIFIED", "reason": "STRICT_REGRESSION", **common}
        if not has_dividend:
            return {"ok": True, "verdict": "KEEP_RECERTIFIED", "reason": "NO_MEASURABLE_DIVIDEND", **common}
        return {"ok": True, "verdict": "DROP_CANDIDATE", "gate_mode": "STRICT_ZERO_REGRESSION", **common}

    if len(fam_means) < 2:
        return {"ok": False, "verdict": "UNVERIFIABLE_HOLD", "reason": "INSUFFICIENT_FAMILIES_FOR_TOST", **common}
    if not has_dividend:
        return {"ok": True, "verdict": "KEEP_RECERTIFIED", "reason": "NO_MEASURABLE_DIVIDEND", **common}
    if ci_lo >= -delta and ci_hi <= delta:
        return {"ok": True, "verdict": "DROP_CANDIDATE", "gate_mode": "TOST_EQUIVALENT", **common}
    if ci_lo > delta and n10 == 0:
        return {"ok": True, "verdict": "DROP_CANDIDATE", "gate_mode": "SUPERIORITY_AFTER_DROP", **common}
    return {"ok": True, "verdict": "KEEP_RECERTIFIED", "reason": "TOST_CI_OUTSIDE_BOUNDS", **common}


def advance_scaffold_state(
    entry: Mapping[str, Any],
    *,
    event: str,
    ablation_result: Mapping[str, Any] | None = None,
    runtime_fingerprint: str = "",
    canary_soak_hours: float = 0.0,
    canary_soak_events: int = 0,
    canary_p0_regressions: int = 0,
    min_soak_hours: float = DEFAULT_CANARY_SOAK_HOURS,
    min_soak_events: int = DEFAULT_MIN_SOAK_EVENTS,
    peer_review_approved: bool = False,
    human_l3_approved: bool = False,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Enforce autonomous lifecycle transitions for one manifest entry (fail-closed)."""
    cur_state = str(entry.get("state") or "ACTIVE").strip()
    eff_cls = str(entry.get("effective_classification") or entry.get("classification") or CLASS_INVARIANT).strip()
    if eff_cls != CLASS_SCAFFOLD and human_l3_approved is not True:
        return {"ok": False, "new_state": cur_state, "reason": "L3_REQUIRED_FOR_INVARIANT"}
    ref_now = (now if now is not None else _now_utc()).isoformat(timespec="seconds")

    if event == "ablation_complete" and cur_state in ("ACTIVE", "KEEP_RECERTIFIED"):
        verdict = str((ablation_result or {}).get("verdict") or "")
        if verdict == "DROP_CANDIDATE":
            return {"ok": True, "new_state": "QUARANTINED", "quarantined_at": ref_now, "reason": "ABLATION_DROP_PASSED"}
        if verdict in ("VETO_KEEP", "KEEP_RECERTIFIED"):
            if runtime_fingerprint and not _is_anon_digest(runtime_fingerprint):
                return {"ok": False, "new_state": cur_state, "reason": "NON_ANONYMOUS_RUNTIME_FINGERPRINT"}
            return {
                "ok": True,
                "new_state": "KEEP_RECERTIFIED",
                "last_recertified_at": ref_now,
                "recertified_for_fingerprint": (
                    _norm_digest(runtime_fingerprint)
                    if runtime_fingerprint
                    else str(entry.get("recertified_for_fingerprint") or "")
                ),
                "reason": verdict,
            }
        return {"ok": False, "new_state": cur_state, "reason": "UNVERIFIABLE_HOLD_NO_TRANSITION"}

    if event == "canary_complete" and cur_state == "QUARANTINED":
        soak_h = _finite_float(canary_soak_hours)
        min_h = _finite_float(min_soak_hours)
        if soak_h is None or min_h is None or soak_h < 0.0 or min_h <= 0.0:
            return {"ok": False, "new_state": cur_state, "reason": "INVALID_SOAK_HOURS"}
        if (
            isinstance(canary_soak_events, bool)
            or not isinstance(canary_soak_events, int)
            or canary_soak_events < 0
            or isinstance(min_soak_events, bool)
            or not isinstance(min_soak_events, int)
            or min_soak_events <= 0
            or isinstance(canary_p0_regressions, bool)
            or not isinstance(canary_p0_regressions, int)
            or canary_p0_regressions < 0
        ):
            return {"ok": False, "new_state": cur_state, "reason": "INVALID_SOAK_COUNTER"}
        if canary_p0_regressions > 0:
            return {
                "ok": True,
                "new_state": "KEEP_RECERTIFIED",
                "last_recertified_at": ref_now,
                "rollback_required": True,
                "reason": "CANARY_P0_ROLLBACK",
            }
        if soak_h < min_h or canary_soak_events < min_soak_events:
            return {"ok": False, "new_state": cur_state, "reason": "HOLD_INSUFFICIENT_SOAK"}
        return {"ok": True, "new_state": "SUNSET_PR", "rollback_required": False, "reason": "CANARY_SOAK_PASSED"}

    if event == "merge_pr" and cur_state == "SUNSET_PR":
        if peer_review_approved is not True:
            return {"ok": False, "new_state": cur_state, "reason": "PEER_REVIEW_REQUIRED"}
        return {"ok": True, "new_state": "RETIRED", "retired_at": ref_now, "reason": "SUNSET_PR_MERGED"}

    return {"ok": False, "new_state": cur_state, "reason": f"INVALID_TRANSITION:{cur_state}:{event}"}


def _build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="python3 -m go_os_guard.scaffolding_sunset",
        description="Autonomous Scaffolding Sunset & Crutch-Ablation Loop.",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_val = sub.add_parser("validate-manifest")
    p_val.add_argument("--manifest", required=True)
    p_trg = sub.add_parser("check-triggers")
    p_trg.add_argument("--manifest", required=True)
    p_trg.add_argument("--runtime-fingerprint", default="")
    p_trg.add_argument("--milestone-changed", action="store_true")
    p_abl = sub.add_parser("eval-ablation")
    p_abl.add_argument("--receipt", required=True)
    p_abl.add_argument("--expected-lock-sha256", required=True)
    p_abl.add_argument("--expected-delta", type=float, default=None)
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(list(argv) if argv is not None else None)
    if args.cmd == "validate-manifest":
        res = validate_manifest(json.loads(Path(args.manifest).read_text(encoding="utf-8")))
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["ok"] else 2
    if args.cmd == "check-triggers":
        res = evaluate_sunset_triggers(
            json.loads(Path(args.manifest).read_text(encoding="utf-8")),
            current_runtime_fingerprint=args.runtime_fingerprint,
            milestone_changed=bool(args.milestone_changed),
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["ok"] else 2
    res = evaluate_ablation_receipt(
        json.loads(Path(args.receipt).read_text(encoding="utf-8")),
        expected_lock_sha256=args.expected_lock_sha256,
        expected_delta=args.expected_delta,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") and res.get("verdict") == "DROP_CANDIDATE" else 2


if __name__ == "__main__":
    raise SystemExit(main())
