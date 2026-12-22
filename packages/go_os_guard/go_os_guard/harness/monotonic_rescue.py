"""Pure Oracle-Verified Monotonic Failure-Rescue Policy (GO OS Self-Evolving Harness Gen-18).

Strictly monotonic failure-rescue primitives with zero LLM-judge overhead:
  1. `should_spawn_rescue_challenger`: returns False whenever Candidate 0 abstained
     (preserving 0% unsolvable FDR) or already achieved `(oracle_passed=True AND submitted=True)`.
  2. `select_monotonic_winner`: strictly maximizes `(oracle_passed, submitted)` with
     deterministic tie-break to Candidate 0.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence


def should_spawn_rescue_challenger(
    *,
    submitted: bool,
    abstained: bool,
    oracle_passed: bool,
) -> bool:
    """Spawn a rescue challenger strictly on non-abstained oracle failure or non-submission."""
    if abstained:
        return False
    return (not bool(oracle_passed)) or (not bool(submitted))


def select_monotonic_winner(candidates: Sequence[Mapping[str, Any]]) -> int:
    """Select strictly dominating candidate maximizing `(oracle_passed, submitted)` (tie-break to index 0)."""
    if not candidates:
        raise ValueError("EMPTY_RESCUE_CANDIDATES")
    c0 = candidates[0]
    best_idx = 0
    best_key = (1 if c0.get("oracle_passed") else 0, 1 if c0.get("submitted") else 0)
    for idx, c in enumerate(candidates[1:], start=1):
        key = (1 if c.get("oracle_passed") else 0, 1 if c.get("submitted") else 0)
        if key > best_key:
            best_key = key
            best_idx = idx
    return best_idx
