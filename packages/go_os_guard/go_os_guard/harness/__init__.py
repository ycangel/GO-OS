"""GO OS Self-Evolving Agent Harness Primitives (Gen-18, Zero Dependencies).

Pure Python stdlib runtime primitives proven through 18 generations of paired
anti-cheat harness evolution (6 wins / 0 losses, two-sided McNemar p = 0.03125,
pass^3 67.5% -> 77.5%, 0 sealed holdout regressions, 0.0% unsolvable FDR):

  - `edge_probe`: Read-only confined offline Python edge-case self-probe with AST
    firewall, frozen audit-hook closures, protected-path exclusion, and resource caps.
  - `harness_guards`: Spec-contract checklist pre-submit gate, 3x/2-step action-loop
    circuit breaker, and Probe-First budget/setup-error auto-repair guard.
  - `transactional_checkpoint`: Binary-safe atomic best-green workspace snapshot and
    automatic rollback eliminating late-step self-sabotage.
  - `monotonic_rescue`: Zero-LLM-judge strictly monotonic failure-rescue gate preserving
    0% unsolvable false-discovery rate while rescuing failed solvable runs.
  - `path_guard`: Fail-closed path normalization, traversal guard, and glob overlap check.
"""
from __future__ import annotations

from go_os_guard.harness.edge_probe import (
    run_docker_edge_probe,
    run_sandboxed_edge_probe,
)
from go_os_guard.harness.harness_guards import (
    ProbeFirstBudgetGuard,
    build_pre_submit_verification_nudge,
    detect_action_loop,
    detect_setup_or_import_error,
    extract_spec_verification_targets,
)
from go_os_guard.harness.monotonic_rescue import (
    select_monotonic_winner,
    should_spawn_rescue_challenger,
)
from go_os_guard.harness.path_guard import (
    check_unsafe_path,
    norm_path,
    patterns_overlap,
)
from go_os_guard.harness.transactional_checkpoint import TransactionalWorkspaceGuard

__all__ = [
    "ProbeFirstBudgetGuard",
    "TransactionalWorkspaceGuard",
    "build_pre_submit_verification_nudge",
    "check_unsafe_path",
    "detect_action_loop",
    "detect_setup_or_import_error",
    "extract_spec_verification_targets",
    "norm_path",
    "patterns_overlap",
    "run_docker_edge_probe",
    "run_sandboxed_edge_probe",
    "select_monotonic_winner",
    "should_spawn_rescue_challenger",
]
