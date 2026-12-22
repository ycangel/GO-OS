"""GO OS Guard — Zero-Dependency Executable RSI Verification & Guardrail Kit.

Apache-2.0 · Copyright 2026 Angelo Yu / PIX Moving and contributors.

Modules:
  - `ast_guard`: Zero-token deterministic Python AST invariants (`GO-AST-000..010`) + line ratchets.
  - `exec_verifier`: Two-Tier Cascade + Probe-First zero-`.git` sandboxed executable verifier.
  - `eval_spec`: `GO-EVAL-SPEC v1.0` statistical anti-Goodhart paired evaluation & physical oracle gate.
  - `physical_oracle`: 4-Layer Anti-Cheat Physical Benchmark Verifier (AST cheat scan, hidden distributions, interleaved A/B + Null Control `N0`, signed receipts).
  - `veto_ledger`: Zero-PII Human Architecture Veto Ledger for distilling human judgment into rules.
  - `public_leak_guard`: Fail-closed secret, PII, personal-path, and custom-term release scanner.
  - `harness`: Gen-18 self-evolving coding-agent harness primitives (`edge_probe`, `harness_guards`, `transactional_checkpoint`, `monotonic_rescue`, `path_guard`) proven at p = 0.03125 with 0 sealed holdout regressions.
"""
from __future__ import annotations

__version__ = "0.7.0b1"
__all__ = ["__version__"]
