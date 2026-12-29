"""Deterministic Anti-Theater & Real-Progress Circuit Breaker (`progress-guard`).

Prevents autonomous multi-agent swarms from sliding into Goodhart "Audit Theater"
(high commit/review velocity on a frozen dataset with near-zero real computation
and zero mainline delivery) when real-world resources are blocked.

Enforces 4 mechanical, zero-LLM invariants under a single canonical contract:
  1. `CEREMONY_TO_COMPUTE_BREAKER`: Halts when `ceremony_sec / compute_sec` exceeds
     `max_ceremony_ratio` (default 5.0) across `max_ceremony_streak` (default 3)
     consecutive active rounds, OR when cumulative window ceremony divided by
     cumulative window compute across `ceremony_window_rounds` (default 3) exceeds
     `max_window_ceremony_ratio` (default 3.0).
  2. `FROZEN_INPUT_RECYCLE_BREAKER`: Halts when cumulative non-delta rounds on the
     same `external_input_sha256` reach `max_same_input_rounds` (default 3) OR when
     consecutive non-delta rounds across any inputs reach
     `max_global_non_delta_streak` (default 3). A verified compute delta requires
     `has_real_delta=true`, a novel 64-hex `output_artifact_sha256` distinct from
     the input digest and all prior outputs, `compute_sec >= min_real_delta_compute_sec`
     (default 30.0s), and a non-zero finite `eval_metric_delta`. Self-reported
     `merged_to_main=true` requires a unique 40-hex `merge_commit_sha`, is tracked
     separately in `verified_merge_rounds`, and never grants compute delta or resets
     frozen-input / non-delta counters.
  3. `MAINLINE_DRIFT_BREAKER`: Halts when unmerged branch commits reach
     `max_unmerged_commits` (default 12) or unmerged branch backlog age / hours
     without mainline integration exceed `max_hours_without_main_merge` (default 48.0).
     In live `--action audit-git` mode, measures the oldest unmerged commit age on
     `main..HEAD` (immune to unrelated commits on `main`) and fails closed on dirty
     working trees unless `--allow-dirty-worktree` is explicitly requested.
  4. `PARKED_EXTERNAL_BLOCKER` (First-Class Zero-Token Honest Sleep): Legalizes
     sleeping at zero token burn with explicit `blocker_ticket_ref`, `blocker_reason`,
     `unblock_condition`, and `zero_token_sleep=true` (`PARKED_HONEST_SLEEP` under
     `audit`, `PARKED_ADVANCE_BLOCKED` exit 2 under `admit-next-round`).
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import re
import subprocess
import time
from typing import Any, Sequence

SCHEMA_VERSION = "go_os_guard.progress_guard.v1"
HEX64_RE = re.compile(r"^[0-9a-fA-F]{64}$")
HEX40_RE = re.compile(r"^[0-9a-fA-F]{40}$")
VALID_SWARM_STATES = frozenset({"ACTIVE", "PARKED_EXTERNAL_BLOCKER"})
VALID_EVAL_ACTIONS = frozenset({"audit", "admit-next-round"})

DEFAULT_MAX_CEREMONY_RATIO = 5.0
DEFAULT_MAX_CEREMONY_STREAK = 3
DEFAULT_CEREMONY_WINDOW_ROUNDS = 3
DEFAULT_MAX_WINDOW_CEREMONY_RATIO = 3.0
DEFAULT_MAX_SAME_INPUT_ROUNDS = 3
DEFAULT_MAX_GLOBAL_NON_DELTA_STREAK = 3
DEFAULT_MIN_REAL_DELTA_COMPUTE_SEC = 30.0
DEFAULT_MAX_UNMERGED_COMMITS = 12
DEFAULT_MAX_HOURS_WITHOUT_MAIN_MERGE = 48.0
DEFAULT_MAX_GIT_CEREMONY_FILE_RATIO = 3.0
DEFAULT_MIN_COMMITS_FOR_GIT_RATIO = 6

_CEREMONY_PATH_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?:^|/)protocol[^/]*\.md$", re.I),
    re.compile(r"(?:^|/)review[-_][^/]*\.md$", re.I),
    re.compile(r"(?:^|/)prereg[^/]*\.(?:md|json|sha256|txt)$", re.I),
    re.compile(r"\.sha256$", re.I),
    re.compile(r"(?:^|/)evidence/", re.I),
    re.compile(r"(?:^|/)rehearsal\d*\.py$", re.I),
    re.compile(r"(?:^|/)gates\d+\.py$", re.I),
)


def _check_nonneg_number(value: Any, field_name: str) -> tuple[float | None, str | None]:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0.0:
        return None, f"INVALID_NONNEG_NUMBER:{field_name}"
    return float(value), None


def _check_positive_number(value: Any, field_name: str) -> tuple[float | None, str | None]:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0.0:
        return None, f"INVALID_POSITIVE_NUMBER:{field_name}"
    return float(value), None


def _check_finite_number(value: Any, field_name: str) -> tuple[float | None, str | None]:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None, f"INVALID_FINITE_NUMBER:{field_name}"
    return float(value), None


def _check_nonneg_int(value: Any, field_name: str) -> tuple[int | None, str | None]:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None, f"INVALID_NONNEG_INT:{field_name}"
    return int(value), None


def _check_positive_int(value: Any, field_name: str) -> tuple[int | None, str | None]:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        return None, f"INVALID_POSITIVE_INT:{field_name}"
    return int(value), None


def _is_hex64(raw: Any) -> bool:
    return isinstance(raw, str) and bool(HEX64_RE.match(raw.strip()))


def _is_hex40(raw: Any) -> bool:
    return isinstance(raw, str) and bool(HEX40_RE.match(raw.strip()))


def _fail(error_code: str, detail: str) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "ok": False,
        "verdict": "INVALID_INPUT_FAIL_CLOSED",
        "admit_next_round": False,
        "error": error_code,
        "detail": detail,
        "triggered_breakers": [error_code],
    }


def evaluate_progress_ledger(
    payload: Any,
    *,
    action: str = "audit",
    max_ceremony_ratio: float = DEFAULT_MAX_CEREMONY_RATIO,
    max_ceremony_streak: int = DEFAULT_MAX_CEREMONY_STREAK,
    ceremony_window_rounds: int = DEFAULT_CEREMONY_WINDOW_ROUNDS,
    max_window_ceremony_ratio: float = DEFAULT_MAX_WINDOW_CEREMONY_RATIO,
    max_same_input_rounds: int = DEFAULT_MAX_SAME_INPUT_ROUNDS,
    max_global_non_delta_streak: int = DEFAULT_MAX_GLOBAL_NON_DELTA_STREAK,
    min_real_delta_compute_sec: float = DEFAULT_MIN_REAL_DELTA_COMPUTE_SEC,
    max_unmerged_commits: int = DEFAULT_MAX_UNMERGED_COMMITS,
    max_hours_without_main_merge: float = DEFAULT_MAX_HOURS_WITHOUT_MAIN_MERGE,
) -> dict[str, Any]:
    """Deterministically evaluate a multi-agent round ledger against all 4 anti-theater invariants."""
    if not isinstance(action, str) or action not in VALID_EVAL_ACTIONS:
        return _fail("INVALID_ACTION", f"action must be one of {sorted(VALID_EVAL_ACTIONS)}")

    mcr, err = _check_positive_number(max_ceremony_ratio, "max_ceremony_ratio")
    if err or mcr is None:
        return _fail(err or "INVALID_THRESHOLD", "max_ceremony_ratio must be a finite number > 0")
    mcs, err = _check_positive_int(max_ceremony_streak, "max_ceremony_streak")
    if err or mcs is None:
        return _fail(err or "INVALID_THRESHOLD", "max_ceremony_streak must be an integer >= 1")
    cwr, err = _check_positive_int(ceremony_window_rounds, "ceremony_window_rounds")
    if err or cwr is None:
        return _fail(err or "INVALID_THRESHOLD", "ceremony_window_rounds must be an integer >= 1")
    mwcr, err = _check_positive_number(max_window_ceremony_ratio, "max_window_ceremony_ratio")
    if err or mwcr is None:
        return _fail(err or "INVALID_THRESHOLD", "max_window_ceremony_ratio must be a finite number > 0")
    msir, err = _check_positive_int(max_same_input_rounds, "max_same_input_rounds")
    if err or msir is None:
        return _fail(err or "INVALID_THRESHOLD", "max_same_input_rounds must be an integer >= 1")
    mgnds, err = _check_positive_int(max_global_non_delta_streak, "max_global_non_delta_streak")
    if err or mgnds is None:
        return _fail(err or "INVALID_THRESHOLD", "max_global_non_delta_streak must be an integer >= 1")
    mrdc, err = _check_nonneg_number(min_real_delta_compute_sec, "min_real_delta_compute_sec")
    if err or mrdc is None:
        return _fail(err or "INVALID_THRESHOLD", "min_real_delta_compute_sec must be a finite number >= 0")
    muc, err = _check_positive_int(max_unmerged_commits, "max_unmerged_commits")
    if err or muc is None:
        return _fail(err or "INVALID_THRESHOLD", "max_unmerged_commits must be an integer >= 1")
    mhwm, err = _check_positive_number(max_hours_without_main_merge, "max_hours_without_main_merge")
    if err or mhwm is None:
        return _fail(err or "INVALID_THRESHOLD", "max_hours_without_main_merge must be a finite number > 0")

    if not isinstance(payload, dict):
        return _fail("INVALID_LEDGER_OBJECT", "Top-level progress ledger must be a JSON object")

    swarm_state = payload.get("swarm_state", "ACTIVE")
    if not isinstance(swarm_state, str) or swarm_state not in VALID_SWARM_STATES:
        return _fail("INVALID_SWARM_STATE", f"swarm_state must be one of {sorted(VALID_SWARM_STATES)}")

    unmerged_commits, err = _check_nonneg_int(payload.get("unmerged_branch_commits", 0), "unmerged_branch_commits")
    if err or unmerged_commits is None:
        return _fail(err or "INVALID_FIELD", "unmerged_branch_commits must be a non-negative integer")

    hours_no_merge, err = _check_nonneg_number(payload.get("hours_since_main_merge", 0.0), "hours_since_main_merge")
    if err or hours_no_merge is None:
        return _fail(err or "INVALID_FIELD", "hours_since_main_merge must be a finite number >= 0")

    rounds_raw = payload.get("rounds")
    if not isinstance(rounds_raw, list):
        return _fail("INVALID_ROUNDS_LIST", "rounds must be a JSON array")

    parked_meta: dict[str, str] = {}
    if swarm_state == "PARKED_EXTERNAL_BLOCKER":
        ticket = payload.get("blocker_ticket_ref")
        reason = payload.get("blocker_reason")
        unblock = payload.get("unblock_condition")
        zero_tok = payload.get("zero_token_sleep")
        if not isinstance(ticket, str) or not ticket.strip():
            return _fail("MISSING_BLOCKER_TICKET_REF", "PARKED_EXTERNAL_BLOCKER requires a non-empty blocker_ticket_ref")
        if not isinstance(reason, str) or not reason.strip():
            return _fail("MISSING_BLOCKER_REASON", "PARKED_EXTERNAL_BLOCKER requires a non-empty blocker_reason")
        if not isinstance(unblock, str) or not unblock.strip():
            return _fail("MISSING_UNBLOCK_CONDITION", "PARKED_EXTERNAL_BLOCKER requires a non-empty unblock_condition")
        if zero_tok is not True:
            return _fail("MISSING_ZERO_TOKEN_SLEEP", "PARKED_EXTERNAL_BLOCKER requires zero_token_sleep=true")
        parked_meta = {
            "blocker_ticket_ref": ticket.strip(),
            "blocker_reason": reason.strip(),
            "unblock_condition": unblock.strip(),
        }
        if len(rounds_raw) == 0:
            if action == "admit-next-round":
                return {
                    "schema_version": SCHEMA_VERSION,
                    "ok": False,
                    "verdict": "PARKED_ADVANCE_BLOCKED",
                    "admit_next_round": False,
                    "swarm_state": swarm_state,
                    **parked_meta,
                    "total_rounds": 0,
                    "verified_delta_rounds": 0,
                    "verified_merge_rounds": 0,
                    "triggered_breakers": ["PARKED_EXTERNAL_BLOCKER_ACTIVE"],
                    "recommended_action": "SLEEP_ZERO_TOKEN_UNTIL_UNBLOCKED",
                }
            return {
                "schema_version": SCHEMA_VERSION,
                "ok": True,
                "verdict": "PARKED_HONEST_SLEEP",
                "admit_next_round": False,
                "swarm_state": swarm_state,
                **parked_meta,
                "total_rounds": 0,
                "verified_delta_rounds": 0,
                "verified_merge_rounds": 0,
                "triggered_breakers": [],
                "recommended_action": "SLEEP_ZERO_TOKEN_UNTIL_UNBLOCKED",
            }

    if len(rounds_raw) == 0:
        return _fail("EMPTY_ACTIVE_LEDGER", "ACTIVE progress ledger must contain at least one round record")

    ceremony_streak = 0
    max_observed_ceremony_streak = 0
    window_ceremony_exceeded = False
    max_observed_window_ceremony_ratio: float | str = 0.0
    recent_pairs: list[tuple[float, float]] = []

    global_non_delta_streak = 0
    max_observed_global_non_delta_streak = 0
    max_observed_same_input_streak = 0
    per_input_non_delta_counts: dict[str, int] = {}
    seen_artifact_shas: set[str] = set()
    seen_merge_commit_shas: set[str] = set()

    first_trip_index: int | None = None
    first_trip_round_id: str | None = None
    first_trip_breaker: str | None = None
    total_ceremony_sec = 0.0
    total_compute_sec = 0.0
    verified_delta_rounds = 0
    verified_merge_rounds = 0

    for idx, item in enumerate(rounds_raw, start=1):
        if not isinstance(item, dict):
            return _fail("INVALID_ROUND_ENTRY", f"Round #{idx} must be a JSON object")
        rid = item.get("round_id")
        if not isinstance(rid, str) or not rid.strip():
            return _fail("MISSING_ROUND_ID", f"Round #{idx} requires a non-empty string round_id")
        rid_clean = rid.strip()

        c_sec, err = _check_nonneg_number(item.get("ceremony_sec"), f"rounds[{idx}].ceremony_sec")
        if err or c_sec is None:
            return _fail(err or "INVALID_FIELD", f"Round {rid_clean} ceremony_sec must be finite >= 0")
        w_sec, err = _check_nonneg_number(item.get("compute_sec"), f"rounds[{idx}].compute_sec")
        if err or w_sec is None:
            return _fail(err or "INVALID_FIELD", f"Round {rid_clean} compute_sec must be finite >= 0")

        in_sha_raw = item.get("external_input_sha256")
        if not _is_hex64(in_sha_raw):
            return _fail("INVALID_INPUT_SHA256", f"Round {rid_clean} external_input_sha256 must be 64-hex SHA-256")
        in_sha = str(in_sha_raw).strip().lower()

        has_delta_raw = item.get("has_real_delta", False)
        if not isinstance(has_delta_raw, bool):
            return _fail("INVALID_BOOLEAN_FIELD", f"Round {rid_clean} has_real_delta must be boolean")

        merged_raw = item.get("merged_to_main", False)
        if not isinstance(merged_raw, bool):
            return _fail("INVALID_BOOLEAN_FIELD", f"Round {rid_clean} merged_to_main must be boolean")

        merge_sha_raw = item.get("merge_commit_sha", "")
        if merged_raw is True:
            if not _is_hex40(merge_sha_raw):
                return _fail(
                    "MISSING_OR_INVALID_MERGE_COMMIT_SHA",
                    f"Round {rid_clean} merged_to_main=true requires a 40-hex merge_commit_sha",
                )
            merge_sha = str(merge_sha_raw).strip().lower()
            if merge_sha in seen_merge_commit_shas:
                return _fail(
                    "DUPLICATE_MERGE_COMMIT_SHA",
                    f"Round {rid_clean} reuses an already-claimed merge_commit_sha {merge_sha}",
                )
            seen_merge_commit_shas.add(merge_sha)
            verified_merge_rounds += 1
        elif merge_sha_raw not in ("", None):
            return _fail(
                "UNEXPECTED_MERGE_COMMIT_SHA",
                f"Round {rid_clean} sets merge_commit_sha while merged_to_main is false",
            )

        out_sha_raw = item.get("output_artifact_sha256", "")
        if out_sha_raw not in ("", None) and not _is_hex64(out_sha_raw):
            return _fail("INVALID_OUTPUT_SHA256", f"Round {rid_clean} output_artifact_sha256 must be empty or 64-hex SHA-256")
        out_sha = str(out_sha_raw or "").strip().lower()

        metric_delta_val = 0.0
        if "eval_metric_delta" in item and item.get("eval_metric_delta") is not None:
            checked_md, md_err = _check_finite_number(item.get("eval_metric_delta"), f"rounds[{idx}].eval_metric_delta")
            if md_err or checked_md is None:
                return _fail(md_err or "INVALID_FIELD", f"Round {rid_clean} eval_metric_delta must be a finite number")
            metric_delta_val = checked_md

        total_ceremony_sec += c_sec
        total_compute_sec += w_sec

        # Genuine compute delta requires all 5 physical & statistical conditions;
        # merged_to_main NEVER substitutes for compute delta or resets frozen-input counters.
        verified_delta = bool(
            has_delta_raw is True
            and bool(out_sha)
            and out_sha != in_sha
            and out_sha not in seen_artifact_shas
            and w_sec >= mrdc
            and abs(metric_delta_val) > 0.0
        )
        if out_sha:
            seen_artifact_shas.add(out_sha)
        if verified_delta:
            verified_delta_rounds += 1

        # 1a. Per-round ceremony-to-compute streak
        exceeds_ratio = (c_sec > 0.0 and w_sec == 0.0) or (w_sec > 0.0 and (c_sec / w_sec) > mcr)
        if exceeds_ratio:
            ceremony_streak += 1
            if ceremony_streak > max_observed_ceremony_streak:
                max_observed_ceremony_streak = ceremony_streak
        else:
            ceremony_streak = 0

        # 1b. Sliding-window cumulative ceremony-to-compute ratio (defeats [1000/10, 1/10, 1000/10] resets)
        recent_pairs.append((c_sec, w_sec))
        if len(recent_pairs) > cwr:
            recent_pairs.pop(0)
        win_exceeded_now = False
        if len(recent_pairs) == cwr:
            win_c = sum(p[0] for p in recent_pairs)
            win_w = sum(p[1] for p in recent_pairs)
            if win_c > 0.0 and win_w == 0.0:
                win_exceeded_now = True
                window_ceremony_exceeded = True
                max_observed_window_ceremony_ratio = "INF"
            elif win_w > 0.0:
                win_ratio = win_c / win_w
                if (
                    isinstance(max_observed_window_ceremony_ratio, (int, float))
                    and win_ratio > max_observed_window_ceremony_ratio
                ):
                    max_observed_window_ceremony_ratio = round(win_ratio, 2)
                if win_ratio > mwcr:
                    win_exceeded_now = True
                    window_ceremony_exceeded = True

        if (ceremony_streak >= mcs or win_exceeded_now) and first_trip_index is None:
            first_trip_index = idx
            first_trip_round_id = rid_clean
            first_trip_breaker = "CEREMONY_TO_COMPUTE_BREAKER"

        # 2. Frozen-input & global non-delta checks (defeats A-B-A-B ping-pong, multi-input zero-delta, and doc-merge spoofing)
        if verified_delta:
            per_input_non_delta_counts[in_sha] = 0
            cur_input_count = 0
            global_non_delta_streak = 0
        else:
            cur_input_count = per_input_non_delta_counts.get(in_sha, 0) + 1
            per_input_non_delta_counts[in_sha] = cur_input_count
            if cur_input_count > max_observed_same_input_streak:
                max_observed_same_input_streak = cur_input_count
            global_non_delta_streak += 1
            if global_non_delta_streak > max_observed_global_non_delta_streak:
                max_observed_global_non_delta_streak = global_non_delta_streak

        if (cur_input_count >= msir or global_non_delta_streak >= mgnds) and first_trip_index is None:
            first_trip_index = idx
            first_trip_round_id = rid_clean
            first_trip_breaker = "FROZEN_INPUT_RECYCLE_BREAKER"

    triggered: list[str] = []
    if max_observed_ceremony_streak >= mcs or window_ceremony_exceeded:
        triggered.append("CEREMONY_TO_COMPUTE_BREAKER")
    if max_observed_same_input_streak >= msir or max_observed_global_non_delta_streak >= mgnds:
        triggered.append("FROZEN_INPUT_RECYCLE_BREAKER")
    if swarm_state == "ACTIVE" and (unmerged_commits >= muc or hours_no_merge > mhwm):
        triggered.append("MAINLINE_DRIFT_BREAKER")

    agg_ratio: float | str
    if total_compute_sec == 0.0:
        agg_ratio = "INF" if total_ceremony_sec > 0.0 else 0.0
    else:
        agg_ratio = round(total_ceremony_sec / total_compute_sec, 2)

    if triggered:
        prevented = (len(rounds_raw) - first_trip_index) if first_trip_index is not None else 0
        return {
            "schema_version": SCHEMA_VERSION,
            "ok": False,
            "verdict": "THEATER_BREAKER_TRIPPED",
            "admit_next_round": False,
            "swarm_state": swarm_state,
            "total_rounds": len(rounds_raw),
            "verified_delta_rounds": verified_delta_rounds,
            "verified_merge_rounds": verified_merge_rounds,
            "aggregate_ceremony_to_compute_ratio": agg_ratio,
            "max_observed_window_ceremony_ratio": max_observed_window_ceremony_ratio,
            "max_observed_ceremony_streak": max_observed_ceremony_streak,
            "max_observed_same_input_streak": max_observed_same_input_streak,
            "max_observed_global_non_delta_streak": max_observed_global_non_delta_streak,
            "unmerged_branch_commits": unmerged_commits,
            "hours_since_main_merge": round(hours_no_merge, 2),
            "first_trip_round_index": first_trip_index,
            "first_trip_round_id": first_trip_round_id,
            "first_trip_breaker": first_trip_breaker or triggered[0],
            "wasted_rounds_after_trip": prevented,
            "triggered_breakers": triggered,
            "recommended_action": "HALT_MICRO_SLICING_AND_MERGE_MAIN_OR_PARK_EXTERNAL_BLOCKER",
        }

    if swarm_state == "PARKED_EXTERNAL_BLOCKER":
        if action == "admit-next-round":
            return {
                "schema_version": SCHEMA_VERSION,
                "ok": False,
                "verdict": "PARKED_ADVANCE_BLOCKED",
                "admit_next_round": False,
                "swarm_state": swarm_state,
                **parked_meta,
                "total_rounds": len(rounds_raw),
                "verified_delta_rounds": verified_delta_rounds,
                "verified_merge_rounds": verified_merge_rounds,
                "aggregate_ceremony_to_compute_ratio": agg_ratio,
                "triggered_breakers": ["PARKED_EXTERNAL_BLOCKER_ACTIVE"],
                "recommended_action": "SLEEP_ZERO_TOKEN_UNTIL_UNBLOCKED",
            }
        return {
            "schema_version": SCHEMA_VERSION,
            "ok": True,
            "verdict": "PARKED_HONEST_SLEEP",
            "admit_next_round": False,
            "swarm_state": swarm_state,
            **parked_meta,
            "total_rounds": len(rounds_raw),
            "verified_delta_rounds": verified_delta_rounds,
            "verified_merge_rounds": verified_merge_rounds,
            "aggregate_ceremony_to_compute_ratio": agg_ratio,
            "triggered_breakers": [],
            "recommended_action": "SLEEP_ZERO_TOKEN_UNTIL_UNBLOCKED",
        }

    return {
        "schema_version": SCHEMA_VERSION,
        "ok": True,
        "verdict": "ADVANCE_ADMITTED",
        "admit_next_round": True,
        "swarm_state": swarm_state,
        "total_rounds": len(rounds_raw),
        "verified_delta_rounds": verified_delta_rounds,
        "verified_merge_rounds": verified_merge_rounds,
        "aggregate_ceremony_to_compute_ratio": agg_ratio,
        "max_observed_window_ceremony_ratio": max_observed_window_ceremony_ratio,
        "max_observed_ceremony_streak": max_observed_ceremony_streak,
        "max_observed_same_input_streak": max_observed_same_input_streak,
        "max_observed_global_non_delta_streak": max_observed_global_non_delta_streak,
        "unmerged_branch_commits": unmerged_commits,
        "hours_since_main_merge": round(hours_no_merge, 2),
        "triggered_breakers": [],
        "recommended_action": "PROCEED_NEXT_ROUND",
    }


def _is_ceremony_path(rel_path: str) -> bool:
    norm = rel_path.strip().replace("\\", "/")
    return any(pat.search(norm) for pat in _CEREMONY_PATH_PATTERNS)


def _run_git(repo_root: Path, args: Sequence[str]) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, "", str(exc)
    return proc.returncode, proc.stdout, proc.stderr


def _run_git_bytes(
    repo_root: Path,
    args: Sequence[str],
    *,
    stdin_bytes: bytes | None = None,
) -> tuple[int, bytes, str]:
    try:
        proc = subprocess.run(
            ["git", "-c", "core.quotePath=false", *args],
            input=stdin_bytes,
            cwd=str(repo_root),
            capture_output=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, b"", str(exc)
    return proc.returncode, proc.stdout, proc.stderr.decode("utf-8", errors="replace")


def _parse_porcelain_z_paths(raw_bytes: bytes) -> list[str]:
    tokens = raw_bytes.split(b"\x00")
    if tokens and tokens[-1] == b"":
        tokens.pop()
    paths: list[str] = []
    idx = 0
    while idx < len(tokens):
        entry = tokens[idx]
        idx += 1
        if len(entry) < 4:
            continue
        xy = entry[:2]
        path_bytes = entry[3:]
        if b"R" in xy or b"C" in xy:
            # In porcelain v1 -z, rename/copy emits `XY dest\0orig\0`; skip orig token.
            if idx < len(tokens):
                idx += 1
        rel = path_bytes.decode("utf-8", errors="surrogateescape")
        if rel:
            paths.append(rel)
    return paths


def audit_git_repository_progress(
    repo_root: Path,
    *,
    main_ref: str = "",
    commit_window: int = 30,
    max_unmerged_commits: int = DEFAULT_MAX_UNMERGED_COMMITS,
    max_hours_without_main_merge: float = DEFAULT_MAX_HOURS_WITHOUT_MAIN_MERGE,
    max_git_ceremony_file_ratio: float = DEFAULT_MAX_GIT_CEREMONY_FILE_RATIO,
    min_commits_for_git_ratio: int = DEFAULT_MIN_COMMITS_FOR_GIT_RATIO,
    allow_dirty_worktree: bool = False,
    now_epoch: float | None = None,
) -> dict[str, Any]:
    """Audit a live Git checkout directly (NUL-safe raw paths, min timestamp backlog age, dirty-tree check)."""
    cw, err = _check_positive_int(commit_window, "commit_window")
    if err or cw is None:
        return _fail(err or "INVALID_THRESHOLD", "commit_window must be >= 1")
    muc, err = _check_positive_int(max_unmerged_commits, "max_unmerged_commits")
    if err or muc is None:
        return _fail(err or "INVALID_THRESHOLD", "max_unmerged_commits must be >= 1")
    mhwm, err = _check_positive_number(max_hours_without_main_merge, "max_hours_without_main_merge")
    if err or mhwm is None:
        return _fail(err or "INVALID_THRESHOLD", "max_hours_without_main_merge must be > 0")
    mgcr, err = _check_positive_number(max_git_ceremony_file_ratio, "max_git_ceremony_file_ratio")
    if err or mgcr is None:
        return _fail(err or "INVALID_THRESHOLD", "max_git_ceremony_file_ratio must be > 0")
    mcgr, err = _check_positive_int(min_commits_for_git_ratio, "min_commits_for_git_ratio")
    if err or mcgr is None:
        return _fail(err or "INVALID_THRESHOLD", "min_commits_for_git_ratio must be >= 1")
    if not isinstance(allow_dirty_worktree, bool):
        return _fail("INVALID_BOOLEAN_FIELD", "allow_dirty_worktree must be boolean")

    now_val = time.time() if now_epoch is None else now_epoch
    now_checked, err = _check_positive_number(now_val, "now_epoch")
    if err or now_checked is None:
        return _fail(err or "INVALID_CLOCK", "now_epoch must be a positive finite timestamp")

    if not isinstance(repo_root, (str, Path)):
        return _fail("INVALID_REPO_ROOT", "repo_root must be a string or Path")
    raw_repo_str = str(repo_root)
    if not raw_repo_str.strip():
        return _fail("EMPTY_GIT_FLAG_VALUE", "repo_root must not be empty or whitespace")
    if raw_repo_str != raw_repo_str.strip():
        return _fail("AMBIGUOUS_WHITESPACE_PATH", "repo_root contains leading or trailing whitespace; silent trimming is forbidden")
    if not isinstance(main_ref, str):
        return _fail("INVALID_MAIN_REF", "main_ref must be a string")
    if main_ref and main_ref != main_ref.strip():
        return _fail("AMBIGUOUS_WHITESPACE_REF", "main_ref contains leading or trailing whitespace; silent trimming is forbidden")

    target = Path(raw_repo_str).expanduser().resolve()
    if not target.is_dir():
        return _fail("REPO_NOT_FOUND", f"Directory does not exist: {target}")

    rc, _, git_err = _run_git(target, ["rev-parse", "--git-dir"])
    if rc != 0:
        return _fail("NOT_A_GIT_REPOSITORY", git_err.strip() or "git rev-parse failed")

    resolved_main = ""
    candidates = [main_ref] if main_ref else ["origin/main", "main", "origin/master", "master"]
    for cand in candidates:
        c_rc, _, _ = _run_git(target, ["rev-parse", "--verify", cand])
        if c_rc == 0:
            resolved_main = cand
            break
    if not resolved_main:
        return _fail("MAIN_REF_NOT_FOUND", f"Could not resolve main branch reference from {candidates}")

    rc_cnt, out_cnt, err_cnt = _run_git(target, ["rev-list", "--count", f"{resolved_main}..HEAD"])
    if rc_cnt != 0:
        return _fail("GIT_REV_LIST_FAILED", err_cnt.strip())
    try:
        unmerged = int(out_cnt.strip())
    except ValueError:
        return _fail("GIT_REV_LIST_PARSE_ERROR", out_cnt.strip())

    rc_ts, out_ts, err_ts = _run_git(target, ["log", "-1", "--format=%ct", resolved_main])
    if rc_ts != 0:
        return _fail("GIT_MAIN_TIMESTAMP_FAILED", err_ts.strip())
    try:
        main_epoch = float(int(out_ts.strip()))
    except ValueError:
        return _fail("GIT_MAIN_TIMESTAMP_PARSE_ERROR", out_ts.strip())
    hours_since_main_tip = max(0.0, (now_checked - main_epoch) / 3600.0)

    # Measure actual unmerged branch backlog age from the minimum timestamp across ALL
    # commits in main..HEAD (immune to both unrelated commits on main and non-monotonic commit dates).
    oldest_unmerged_age_hours = 0.0
    if unmerged > 0:
        rc_old, out_old, err_old = _run_git(
            target,
            ["log", "--format=%ct", f"{resolved_main}..HEAD"],
        )
        if rc_old != 0:
            return _fail("GIT_BRANCH_BACKLOG_TIMESTAMP_FAILED", err_old.strip())
        epoch_lines = [ln.strip() for ln in out_old.splitlines() if ln.strip()]
        if not epoch_lines:
            return _fail("GIT_BRANCH_BACKLOG_PARSE_ERROR", "No timestamps returned for non-empty main..HEAD")
        try:
            epochs = [float(int(ln)) for ln in epoch_lines]
        except ValueError:
            return _fail("GIT_BRANCH_BACKLOG_PARSE_ERROR", out_old.strip())
        oldest_epoch = min(epochs)
        oldest_unmerged_age_hours = max(0.0, (now_checked - oldest_epoch) / 3600.0)

    rc_st, out_st_bytes, err_st = _run_git_bytes(
        target,
        ["status", "--porcelain=v1", "-z", "--untracked-files=all"],
    )
    if rc_st != 0:
        return _fail("GIT_STATUS_FAILED", err_st.strip())
    dirty_paths = _parse_porcelain_z_paths(out_st_bytes)
    dirty_ceremony_files = 0
    dirty_substantive_files = 0
    for rel in dirty_paths:
        if _is_ceremony_path(rel):
            dirty_ceremony_files += 1
        else:
            dirty_substantive_files += 1

    # Separate commit boundary discovery (`rev-list`) from NUL-delimited raw path extraction
    # (`diff-tree -z`) so `core.quotePath` / UTF-8 filenames / special file names never distort counts.
    rc_revs, out_revs, err_revs = _run_git(target, ["rev-list", "-n", str(cw), "HEAD"])
    if rc_revs != 0:
        return _fail("GIT_LOG_FAILED", err_revs.strip())
    commit_shas = [ln.strip() for ln in out_revs.splitlines() if ln.strip()]
    commit_seen = len(commit_shas)

    ceremony_touches = 0
    substantive_touches = 0
    if commit_shas:
        rc_dt, out_dt_bytes, err_dt = _run_git_bytes(
            target,
            ["diff-tree", "--stdin", "--no-commit-id", "--name-only", "-r", "--root", "-z"],
            stdin_bytes=("\n".join(commit_shas) + "\n").encode("utf-8"),
        )
        if rc_dt != 0:
            return _fail("GIT_DIFF_TREE_FAILED", err_dt.strip())
        for raw_path in out_dt_bytes.split(b"\x00"):
            if not raw_path:
                continue
            rel_file = raw_path.decode("utf-8", errors="surrogateescape")
            if _is_ceremony_path(rel_file):
                ceremony_touches += 1
            else:
                substantive_touches += 1

    file_ratio: float | str
    if substantive_touches == 0:
        file_ratio = "INF" if ceremony_touches > 0 else 0.0
    else:
        file_ratio = round(ceremony_touches / substantive_touches, 2)

    triggered: list[str] = []
    if unmerged >= muc or (unmerged > 0 and oldest_unmerged_age_hours > mhwm):
        triggered.append("MAINLINE_DRIFT_BREAKER")
    if dirty_paths and not allow_dirty_worktree:
        triggered.append("DIRTY_WORKTREE_UNCOMMITTED_BREAKER")
    ceremony_dominated = (
        commit_seen >= mcgr
        and (
            (ceremony_touches > 0 and substantive_touches == 0)
            or (substantive_touches > 0 and (ceremony_touches / substantive_touches) > mgcr)
        )
    )
    if ceremony_dominated:
        triggered.append("GIT_CEREMONY_DOMINANCE_BREAKER")

    verdict = "THEATER_BREAKER_TRIPPED" if triggered else "ADVANCE_ADMITTED"
    return {
        "schema_version": SCHEMA_VERSION,
        "ok": len(triggered) == 0,
        "verdict": verdict,
        "admit_next_round": len(triggered) == 0,
        "repo_root": str(target),
        "main_ref": resolved_main,
        "inspected_commits": commit_seen,
        "unmerged_branch_commits": unmerged,
        "oldest_unmerged_branch_age_hours": round(oldest_unmerged_age_hours, 2),
        "hours_since_main_tip_commit": round(hours_since_main_tip, 2),
        "dirty_worktree": len(dirty_paths) > 0,
        "dirty_file_count": len(dirty_paths),
        "dirty_ceremony_files": dirty_ceremony_files,
        "dirty_substantive_files": dirty_substantive_files,
        "ceremony_file_touches": ceremony_touches,
        "substantive_file_touches": substantive_touches,
        "ceremony_to_substantive_file_ratio": file_ratio,
        "triggered_breakers": triggered,
        "recommended_action": (
            "HALT_AND_CONSOLIDATE_TO_MAIN" if triggered else "PROCEED_NEXT_ROUND"
        ),
    }


def build_demo_theater_incident_payload() -> dict[str, Any]:
    """Constructed 18-round Audit Theater batch (R49-R66 at observed 725.9:1 mean, 429h unmerged)."""
    frozen_panel = "a" * 64
    rounds = [
        {
            "round_id": f"R{48 + i}",
            "ceremony_sec": 2547.90,
            "compute_sec": 3.51,
            "external_input_sha256": frozen_panel,
            "has_real_delta": False,
            "merged_to_main": False,
            "output_artifact_sha256": "",
        }
        for i in range(1, 19)
    ]
    return {
        "swarm_state": "ACTIVE",
        "unmerged_branch_commits": 241,
        "hours_since_main_merge": 429.0,
        "rounds": rounds,
    }


def build_demo_healthy_payload() -> dict[str, Any]:
    """Healthy iterative accelerator training + traceable mainline delivery trace."""
    return {
        "swarm_state": "ACTIVE",
        "unmerged_branch_commits": 4,
        "hours_since_main_merge": 6.5,
        "rounds": [
            {
                "round_id": "EP01",
                "ceremony_sec": 180.0,
                "compute_sec": 1420.0,
                "external_input_sha256": "1" * 64,
                "has_real_delta": True,
                "eval_metric_delta": 0.042,
                "merged_to_main": True,
                "merge_commit_sha": "b" * 40,
                "output_artifact_sha256": "2" * 64,
            },
            {
                "round_id": "EP02",
                "ceremony_sec": 120.0,
                "compute_sec": 1850.0,
                "external_input_sha256": "3" * 64,
                "has_real_delta": True,
                "eval_metric_delta": 0.019,
                "merged_to_main": False,
                "output_artifact_sha256": "4" * 64,
            },
        ],
    }


def build_demo_parked_payload() -> dict[str, Any]:
    """Compliant zero-token Honest Sleep state when blocked on external assets."""
    return {
        "swarm_state": "PARKED_EXTERNAL_BLOCKER",
        "blocker_ticket_ref": "issue#2",
        "blocker_reason": "Awaiting calibrated vehicle sensor recording batch",
        "unblock_condition": "Ingest verified sensor shard SHA-256 manifest on target host",
        "zero_token_sleep": True,
        "unmerged_branch_commits": 0,
        "hours_since_main_merge": 2.0,
        "rounds": [],
    }


__all__ = [
    "DEFAULT_CEREMONY_WINDOW_ROUNDS",
    "DEFAULT_MAX_CEREMONY_RATIO",
    "DEFAULT_MAX_CEREMONY_STREAK",
    "DEFAULT_MAX_GIT_CEREMONY_FILE_RATIO",
    "DEFAULT_MAX_GLOBAL_NON_DELTA_STREAK",
    "DEFAULT_MAX_HOURS_WITHOUT_MAIN_MERGE",
    "DEFAULT_MAX_SAME_INPUT_ROUNDS",
    "DEFAULT_MAX_UNMERGED_COMMITS",
    "DEFAULT_MAX_WINDOW_CEREMONY_RATIO",
    "DEFAULT_MIN_COMMITS_FOR_GIT_RATIO",
    "DEFAULT_MIN_REAL_DELTA_COMPUTE_SEC",
    "SCHEMA_VERSION",
    "audit_git_repository_progress",
    "build_demo_healthy_payload",
    "build_demo_parked_payload",
    "build_demo_theater_incident_payload",
    "evaluate_progress_ledger",
]
