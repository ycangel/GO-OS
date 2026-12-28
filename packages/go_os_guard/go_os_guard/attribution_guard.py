"""5-Bucket 3-Proof Failure Attribution & Dual-Mix Simpson's-Paradox Guard (`go_os_guard.attribution_guard`).

Pure Python stdlib, Fail-Closed:
  1. `classify_failure_record`: Separates failures into 5 mutually exclusive buckets:
     - `justified_choice`: zero-fault external cause or reasonable conservative action.
     - `missing_candidate`: no feasible alternative survived to selection (splits into
       `filtered_out` when feasible candidates existed post-generation vs `generator_gap`).
     - `verified_ranking_error`: requires ALL 3 proofs simultaneously:
         (i) `proof_pre_decision_state` (strictly pre-decision delivered inputs only),
         (ii) `proof_candidate_in_pool` (candidate truly existed in logged pool),
         (iii) `proof_dominant_pre_divergence` (executable alternative stably dominates under
               frozen hard safety constraints prior to interactive divergence).
     - `interaction_assumption_dependent`: outcome depends on how other agents react post-divergence.
     - `insufficient_evidence`: timestamps, candidate pools, or execution traces are incomplete.
  2. `evaluate_attribution_audit`: Tracks `undecided_to_error_false_blame_per_100` (catches
     forced blame when claims mark unresolved clips as ranking errors) and computes Dual-Mix
     aggregation (actual target-domain mix vs fixed shared standardized mix + isolated
     `novel_unresolved` slice) to expose Simpson's paradox / mix-shift illusions.
  3. `verify_pre_decision_invariance`: Counterfactual anti-leakage unit check confirming that
     mutating post-decision environment reactions NEVER alters pre-probe stratum, visible
     candidate set, or probe routing.
"""
from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

BUCKET_JUSTIFIED = "justified_choice"
BUCKET_MISSING = "missing_candidate"
BUCKET_RANKING_ERROR = "verified_ranking_error"
BUCKET_INTERACTION = "interaction_assumption_dependent"
BUCKET_INSUFFICIENT = "insufficient_evidence"

VALID_BUCKETS = frozenset({
    BUCKET_JUSTIFIED,
    BUCKET_MISSING,
    BUCKET_RANKING_ERROR,
    BUCKET_INTERACTION,
    BUCKET_INSUFFICIENT,
})
UNDECIDED_BUCKETS = frozenset({BUCKET_INTERACTION, BUCKET_INSUFFICIENT})


def _strict_nonneg_int(val: Any) -> int | None:
    if isinstance(val, bool) or not isinstance(val, int) or val < 0:
        return None
    return val


def _strict_finite(val: Any) -> float | None:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return None
    out = float(val)
    return out if math.isfinite(out) else None


def classify_failure_record(record: Mapping[str, Any]) -> dict[str, Any]:
    """Fail-closed 5-bucket classification with 3-proof gate and pre-/post-filter split."""
    if not isinstance(record, Mapping):
        return {"bucket": BUCKET_INSUFFICIENT, "sub_bucket": "malformed_record", "three_proofs_passed": False}

    # Proof 1 & trace completeness check first.
    if record.get("evidence_complete") is False or record.get("proof_pre_decision_state") is False:
        return {"bucket": BUCKET_INSUFFICIENT, "sub_bucket": "incomplete_pre_decision_trace", "three_proofs_passed": False}

    if record.get("ego_choice_justified") is True:
        return {"bucket": BUCKET_JUSTIFIED, "sub_bucket": "zero_fault_or_justified", "three_proofs_passed": False}

    post_gen = _strict_nonneg_int(record.get("feasible_candidates_post_gen"))
    post_filter = _strict_nonneg_int(record.get("feasible_candidates_post_filter"))
    if post_gen is not None and post_filter is not None:
        if post_filter > post_gen:
            return {
                "bucket": BUCKET_INSUFFICIENT,
                "sub_bucket": "inconsistent_candidate_counts",
                "feasible_candidates_post_gen": post_gen,
                "feasible_candidates_post_filter": post_filter,
                "three_proofs_passed": False,
            }
        if post_filter == 0:
            sub = "filtered_out" if post_gen > 0 else "generator_gap"
            return {
                "bucket": BUCKET_MISSING,
                "sub_bucket": sub,
                "feasible_candidates_post_gen": post_gen,
                "feasible_candidates_post_filter": post_filter,
                "three_proofs_passed": False,
            }

    p1 = record.get("proof_pre_decision_state") is True
    p2 = record.get("proof_candidate_in_pool") is True
    p3 = record.get("proof_dominant_pre_divergence") is True
    if p1 and p2 and p3:
        return {"bucket": BUCKET_RANKING_ERROR, "sub_bucket": "three_proofs_verified", "three_proofs_passed": True}

    if record.get("depends_on_post_divergence_interaction") is True or (p1 and p2 and not p3):
        return {"bucket": BUCKET_INTERACTION, "sub_bucket": "post_divergence_counterfactual", "three_proofs_passed": False}

    return {"bucket": BUCKET_INSUFFICIENT, "sub_bucket": "missing_required_proofs", "three_proofs_passed": False}


def evaluate_attribution_audit(
    records: Sequence[Mapping[str, Any]],
    *,
    standardized_mix: Mapping[str, float] | None = None,
) -> dict[str, Any]:
    """Audit 5-bucket counts, undecided->error false-blame rate, and Dual-Mix Simpson's paradox."""
    if not isinstance(records, Sequence) or isinstance(records, (str, bytes)) or not records:
        return {"ok": False, "error": "EMPTY_OR_INVALID_RECORDS"}

    bucket_counts = {b: 0 for b in sorted(VALID_BUCKETS)}
    missing_sub_counts = {"filtered_out": 0, "generator_gap": 0}
    undecided_total = 0
    undecided_misclassified_as_error = 0

    stratum_stats: dict[str, dict[str, float]] = {}
    novel_strata_counts: dict[str, int] = {}

    std_weights: dict[str, float] = {}
    if standardized_mix is not None:
        if not isinstance(standardized_mix, Mapping) or not standardized_mix:
            return {"ok": False, "error": "INVALID_STANDARDIZED_MIX"}
        for k, raw_w in standardized_mix.items():
            if not isinstance(k, str):
                return {"ok": False, "error": f"INVALID_MIX_KEY:{k}"}
            sk = k.strip()
            fw = _strict_finite(raw_w)
            if not sk or fw is None or fw < 0.0:
                return {"ok": False, "error": f"INVALID_MIX_WEIGHT:{k}"}
            if sk in std_weights:
                return {"ok": False, "error": f"DUPLICATE_STANDARDIZED_STRATUM:{sk}"}
            std_weights[sk] = fw
        total_w = sum(std_weights.values())
        if total_w <= 0.0 or abs(total_w - 1.0) > 1e-6:
            return {"ok": False, "error": "STANDARDIZED_MIX_WEIGHTS_MUST_SUM_TO_ONE"}

    for idx, rec in enumerate(records):
        if not isinstance(rec, Mapping):
            return {"ok": False, "error": f"MALFORMED_RECORD:{idx}"}
        res = classify_failure_record(rec)
        bucket = res["bucket"]
        bucket_counts[bucket] += 1
        if bucket == BUCKET_MISSING and res["sub_bucket"] in missing_sub_counts:
            missing_sub_counts[res["sub_bucket"]] += 1

        claimed = str(rec.get("claimed_bucket") or "").strip()
        if bucket in UNDECIDED_BUCKETS:
            undecided_total += 1
            if claimed == BUCKET_RANKING_ERROR:
                undecided_misclassified_as_error += 1

        stratum = str(rec.get("pre_decision_stratum") or "").strip()
        net_delta = rec.get("net_correction_delta")
        if stratum and net_delta is not None:
            nd = _strict_finite(net_delta)
            if nd is None:
                return {"ok": False, "error": f"INVALID_NET_CORRECTION_DELTA:{idx}"}
            if std_weights and stratum not in std_weights:
                novel_strata_counts[stratum] = novel_strata_counts.get(stratum, 0) + 1
            else:
                st = stratum_stats.setdefault(stratum, {"count": 0.0, "sum_delta": 0.0})
                st["count"] += 1.0
                st["sum_delta"] += nd

    false_blame_per_100 = (
        round((undecided_misclassified_as_error / undecided_total) * 100.0, 4)
        if undecided_total > 0
        else 0.0
    )

    per_stratum: dict[str, dict[str, float]] = {}
    raw_means: dict[str, float] = {}
    total_n = int(sum(v["count"] for v in stratum_stats.values()))
    actual_weighted: float | None = None
    if stratum_stats and total_n > 0:
        actual_weighted = 0.0
        for s_name in sorted(stratum_stats):
            cnt = stratum_stats[s_name]["count"]
            mean_d = stratum_stats[s_name]["sum_delta"] / cnt
            share = cnt / total_n
            actual_weighted += share * mean_d
            raw_means[s_name] = mean_d
            per_stratum[s_name] = {
                "count": int(cnt),
                "actual_share": round(share, 6),
                "mean_net_delta": round(mean_d, 6),
            }

    positive_std_keys = sorted(k for k, w in std_weights.items() if w > 0.0)
    missing_std_strata = [k for k in positive_std_keys if k not in raw_means]
    std_weighted: float | None = None
    simpson_reversal: bool | None = None
    if not std_weights:
        simpson_status = "INDETERMINATE_NO_STANDARDIZED_MIX"
    elif not stratum_stats or actual_weighted is None:
        simpson_status = "INDETERMINATE_NO_COMPARABLE_RECORDS"
    elif missing_std_strata:
        simpson_status = "INDETERMINATE_MISSING_STANDARDIZED_STRATA"
    else:
        std_weighted = sum(std_weights[k] * raw_means[k] for k in positive_std_keys)
        simpson_reversal = (actual_weighted > 0.0 and std_weighted < 0.0) or (
            actual_weighted < 0.0 and std_weighted > 0.0
        )
        simpson_status = "REVERSAL_DETECTED" if simpson_reversal else "NO_REVERSAL"

    dual_mix: dict[str, Any] = {
        "available": bool(stratum_stats),
        "comparable_record_count": total_n,
        "per_stratum": per_stratum,
        "actual_mix_net_delta": round(actual_weighted, 6) if actual_weighted is not None else None,
        "standardized_mix_net_delta": round(std_weighted, 6) if std_weighted is not None else None,
        "missing_standardized_strata": missing_std_strata,
        "novel_unresolved_strata": dict(sorted(novel_strata_counts.items())),
        "simpson_computable": simpson_status in ("REVERSAL_DETECTED", "NO_REVERSAL"),
        "simpson_status": simpson_status,
        "simpson_paradox_detected": simpson_reversal,
    }

    return {
        "ok": True,
        "schema_version": "go_os.attribution_audit.v1",
        "total_records": len(records),
        "bucket_counts": bucket_counts,
        "missing_candidate_breakdown": missing_sub_counts,
        "undecided_total": undecided_total,
        "undecided_misclassified_as_error": undecided_misclassified_as_error,
        "undecided_to_error_false_blame_per_100": false_blame_per_100,
        "dual_mix_report": dual_mix,
    }


def _validate_nonempty_str(val: Any) -> str | None:
    if not isinstance(val, str):
        return None
    cleaned = val.strip()
    return cleaned if cleaned else None


def _validate_candidate_ids(val: Any) -> list[str] | None:
    """Validate visible_candidate_ids as a list of non-empty string identifiers (empty list [] allowed)."""
    if not isinstance(val, list):
        return None
    out: list[str] = []
    for item in val:
        if not isinstance(item, str):
            return None
        cleaned = item.strip()
        if not cleaned:
            return None
        out.append(cleaned)
    return out


def verify_pre_decision_invariance(
    paired_probes: Sequence[Mapping[str, Any]],
    *,
    require_distinct_post_digest: bool = False,
) -> dict[str, Any]:
    """Verify caller-supplied pre-decision invariance fields across paired original/mutated records.

    Note: This checks caller-supplied pre-decision digests, non-empty identifiers, and field equality
    (plus distinct `post_decision_digest` when supplied or enforced via `require_distinct_post_digest`).
    It does not itself execute the upstream planner or simulator.
    """
    if not isinstance(paired_probes, Sequence) or isinstance(paired_probes, (str, bytes)) or not paired_probes:
        return {"passed": False, "status": "INVALID_PAIRS", "violations": ["EMPTY_OR_INVALID_PAIRS"]}

    violations: list[dict[str, Any]] = []
    all_have_distinct_post_digest = True
    for idx, pair in enumerate(paired_probes):
        if not isinstance(pair, Mapping):
            violations.append({"index": idx, "reason": "MALFORMED_PAIR"})
            all_have_distinct_post_digest = False
            continue
        orig = pair.get("original")
        mut = pair.get("mutated_post_decision")
        if not isinstance(orig, Mapping) or not isinstance(mut, Mapping):
            violations.append({"index": idx, "reason": "MISSING_ORIGINAL_OR_MUTATED"})
            all_have_distinct_post_digest = False
            continue
        cid = str(pair.get("case_id") or f"pair_{idx}").strip()
        d1 = _validate_nonempty_str(orig.get("pre_decision_digest"))
        d2 = _validate_nonempty_str(mut.get("pre_decision_digest"))
        if d1 is None or d2 is None:
            violations.append({"case_id": cid, "reason": "MISSING_PRE_DECISION_DIGEST"})
            all_have_distinct_post_digest = False
            continue
        if d1 != d2:
            violations.append({"case_id": cid, "reason": "PRE_DECISION_INPUTS_NOT_IDENTICAL"})
            all_have_distinct_post_digest = False
            continue

        has_post = ("post_decision_digest" in orig) or ("post_decision_digest" in mut)
        if has_post or require_distinct_post_digest:
            pd1 = _validate_nonempty_str(orig.get("post_decision_digest"))
            pd2 = _validate_nonempty_str(mut.get("post_decision_digest"))
            if pd1 is None or pd2 is None:
                violations.append({"case_id": cid, "reason": "MISSING_OR_INVALID_POST_DECISION_DIGEST"})
                all_have_distinct_post_digest = False
                continue
            if pd1 == pd2:
                violations.append({"case_id": cid, "reason": "POST_DECISION_MUTATION_NOT_DISTINCT"})
                all_have_distinct_post_digest = False
                continue
        else:
            all_have_distinct_post_digest = False

        missing_fields = [
            f for f in ("stratum", "visible_candidate_ids", "selected_probe")
            if orig.get(f) is None or mut.get(f) is None
        ]
        if missing_fields:
            violations.append({"case_id": cid, "reason": "MISSING_INVARIANCE_FIELDS", "missing_fields": missing_fields})
            continue

        invalid_fields: list[str] = []
        s1 = _validate_nonempty_str(orig.get("stratum"))
        s2 = _validate_nonempty_str(mut.get("stratum"))
        if s1 is None or s2 is None:
            invalid_fields.append("stratum")
        c1 = _validate_candidate_ids(orig.get("visible_candidate_ids"))
        c2 = _validate_candidate_ids(mut.get("visible_candidate_ids"))
        if c1 is None or c2 is None:
            invalid_fields.append("visible_candidate_ids")
        p1 = _validate_nonempty_str(orig.get("selected_probe"))
        p2 = _validate_nonempty_str(mut.get("selected_probe"))
        if p1 is None or p2 is None:
            invalid_fields.append("selected_probe")
        if invalid_fields:
            violations.append({
                "case_id": cid,
                "reason": "INVALID_INVARIANCE_FIELD",
                "invalid_fields": invalid_fields,
            })
            continue

        diffs: list[str] = []
        if s1 != s2:
            diffs.append("stratum")
        if c1 != c2:
            diffs.append("visible_candidate_ids")
        if p1 != p2:
            diffs.append("selected_probe")
        if diffs:
            violations.append({"case_id": cid, "reason": "POST_DECISION_LEAKAGE_DETECTED", "drifted_fields": diffs})

    return {
        "passed": len(violations) == 0,
        "status": "INVARIANCE_PASS" if not violations else "ANTI_LEAKAGE_VIOLATION",
        "checked_pairs": len(paired_probes),
        "violation_count": len(violations),
        "counterfactual_digests_distinct": all_have_distinct_post_digest and len(violations) == 0,
        "verification_scope": (
            "Checks caller-supplied pre-decision fields and digests only; "
            "does not execute the upstream planner/simulator or independently verify counterfactual intervention."
        ),
        "violations": violations,
    }
