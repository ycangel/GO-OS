"""Zero-Dependency CLI for GO OS Guard (`go-os-guard`).

Subcommands:
  - `check-ast`: Enforce GO-AST-000..010 deterministic Python AST invariants & repo-relative line ratchets.
  - `check-leaks`: Fail-closed public release leak, secret, IPv4, personal-path & custom-term audit.
  - `audit-tier`: Deterministic Two-Tier Cascade router (`TIER1_STATIC_LENS` vs `TIER2_EXEC_SANDBOX`).
  - `eval-spec`: `GO-EVAL-SPEC v1.0` preregistration lock, bipolar sanity gate, null control, 3-arm (`A3`) paired compare & oracle receipt.
  - `sunset`: Autonomous Scaffolding Sunset & Crutch-Ablation Loop (`validate-manifest` / `check-triggers` / `eval-ablation`).
  - `attribution-check`: 5-Bucket 3-Proof failure attribution, false-blame audit, Dual-Mix Simpson's-paradox & counterfactual anti-leakage check.
  - `veto-ledger`: Zero-PII Human Architecture Veto Ledger (`record` / `distill` / `summary`).
  - `progress-guard`: Deterministic Anti-Theater & Real-Progress Circuit Breaker (`audit` / `admit-next-round` / `audit-git` / `--demo-theater`).
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

from go_os_guard import __version__
from go_os_guard.ast_guard import scan_repository_ast
from go_os_guard.attribution_guard import evaluate_attribution_audit, verify_pre_decision_invariance
from go_os_guard.eval_spec import (
    build_preregistration_lock,
    evaluate_go_eval_spec,
    evaluate_null_negative_control,
    evaluate_pre_race_bipolar_gate,
    validate_physical_oracle_receipt,
)
from go_os_guard.exec_verifier import decide_audit_tier
from go_os_guard.physical_oracle import audit_source_file_anticheat, run_physical_oracle_verification
from go_os_guard.progress_guard import (
    DEFAULT_CEREMONY_WINDOW_ROUNDS,
    DEFAULT_MAX_CEREMONY_RATIO,
    DEFAULT_MAX_CEREMONY_STREAK,
    DEFAULT_MAX_GIT_CEREMONY_FILE_RATIO,
    DEFAULT_MAX_GLOBAL_NON_DELTA_STREAK,
    DEFAULT_MAX_HOURS_WITHOUT_MAIN_MERGE,
    DEFAULT_MAX_SAME_INPUT_ROUNDS,
    DEFAULT_MAX_UNMERGED_COMMITS,
    DEFAULT_MAX_WINDOW_CEREMONY_RATIO,
    DEFAULT_MIN_COMMITS_FOR_GIT_RATIO,
    DEFAULT_MIN_REAL_DELTA_COMPUTE_SEC,
    SCHEMA_VERSION as PROGRESS_GUARD_SCHEMA_VERSION,
    audit_git_repository_progress,
    build_demo_healthy_payload,
    build_demo_parked_payload,
    build_demo_theater_incident_payload,
    evaluate_progress_ledger,
)
from go_os_guard.public_leak_guard import scan_repository
from go_os_guard.scaffolding_sunset import evaluate_ablation_receipt, evaluate_sunset_triggers, validate_manifest
from go_os_guard.veto_ledger import mark_veto_distilled, record_human_veto, summarize_veto_ledger


def _read_json_file(raw_path: str, flag_name: str) -> tuple[Any, dict[str, Any] | None]:
    cleaned = str(raw_path or "").strip()
    if not cleaned:
        return None, {"ok": False, "error": f"MISSING_REQUIRED_FLAG:{flag_name}"}
    fp = Path(cleaned).expanduser()
    if not fp.is_file():
        return None, {"ok": False, "error": f"FILE_NOT_FOUND:{flag_name}", "path": str(fp)}
    try:
        return json.loads(fp.read_text(encoding="utf-8")), None
    except Exception as exc:
        return None, {"ok": False, "error": f"INVALID_JSON:{flag_name}", "detail": str(exc)}


def _load_forbidden_terms(terms: list[str], forbid_file: str) -> list[str]:
    out = [str(t).strip() for t in (terms or []) if str(t).strip()]
    if str(forbid_file or "").strip():
        fp = Path(forbid_file).expanduser()
        if not fp.is_file():
            raise FileNotFoundError(f"FORBID_FILE_NOT_FOUND:{fp}")
        for ln in fp.read_text(encoding="utf-8").splitlines():
            clean = ln.strip()
            if clean and not clean.startswith("#"):
                out.append(clean)
    return out


def cmd_check_ast(args: argparse.Namespace) -> int:
    target = Path(args.repo_root).expanduser().resolve() if args.repo_root else Path.cwd().resolve()
    ratchets: dict[str, int] = {}
    for item in args.ratchet or ():
        if ":" not in item:
            print(json.dumps({"clean": False, "error": f"INVALID_RATCHET_FORMAT:{item}"}, ensure_ascii=False, indent=2))
            return 2
        rel_path, raw_cap = item.rsplit(":", 1)
        try:
            cap_val = int(raw_cap)
        except ValueError:
            print(json.dumps({"clean": False, "error": f"INVALID_RATCHET_CAP:{item}"}, ensure_ascii=False, indent=2))
            return 2
        ratchets[rel_path.strip()] = cap_val
    res = scan_repository_ast(
        [target],
        disabled_rules=args.disable_rule,
        max_file_lines=args.max_file_lines,
        ratcheted_line_caps=ratchets,
    )
    print(json.dumps({"repo_root": str(target), **res}, ensure_ascii=False, indent=2))
    return 0 if res["clean"] else 2


def cmd_check_leaks(args: argparse.Namespace) -> int:
    target = Path(args.repo_root).expanduser().resolve() if args.repo_root else Path.cwd().resolve()
    try:
        extra = _load_forbidden_terms(args.forbid_term, args.forbid_file)
    except FileNotFoundError as exc:
        print(json.dumps({"clean": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 2
    findings = scan_repository(
        target,
        extra_forbidden_terms=extra,
        allowed_emails=args.allow_email,
        tracked_only=bool(args.tracked_only),
        reject_compiled_artifacts=bool(args.reject_compiled_artifacts),
    )
    out = {
        "repo_root": str(target),
        "clean": len(findings) == 0,
        "finding_count": len(findings),
        "findings": findings,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["clean"] else 2


def cmd_audit_tier(args: argparse.Namespace) -> int:
    t1 = {"verdict": args.tier1_verdict, "confidence": args.tier1_confidence} if args.tier1_verdict else None
    out = decide_audit_tier(
        is_pre_release=args.pre_release,
        touches_protected_paths=args.protected,
        risk_tier=args.risk,
        missing_full_suite_evidence=args.missing_full_suite,
        tier1_result=t1,
        confidence_floor=args.confidence_floor,
    )
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def cmd_eval_spec(args: argparse.Namespace) -> int:
    obj, err = _read_json_file(args.input_file, "--input-file")
    if err:
        print(json.dumps(err, ensure_ascii=False, indent=2))
        return 2
    if args.action == "lock":
        out = build_preregistration_lock(obj)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out.get("ok") else 2
    if args.action == "bipolar":
        checks = obj.get("arm_checks", obj) if isinstance(obj, dict) else obj
        expected_arms = obj.get("expected_arms", ()) if isinstance(obj, dict) else ()
        out = evaluate_pre_race_bipolar_gate(checks, expected_arms=expected_arms)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out.get("admitted") else 2
    if args.action == "null-control":
        ratios = obj.get("ratios", obj) if isinstance(obj, dict) else obj
        out = evaluate_null_negative_control(ratios, seed=args.seed)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out.get("passed") else 2
    if args.action == "receipt":
        out = validate_physical_oracle_receipt(obj)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out.get("valid") else 2
    trials = obj.get("trials", obj) if isinstance(obj, dict) else obj
    family_map = obj.get("family_map") if isinstance(obj, dict) else None
    lock_obj = obj.get("preregistration_lock") if isinstance(obj, dict) else None
    if str(args.lock_file or "").strip():
        lock_obj, lerr = _read_json_file(args.lock_file, "--lock-file")
        if lerr:
            print(json.dumps(lerr, ensure_ascii=False, indent=2))
            return 2
    out = evaluate_go_eval_spec(
        trials,
        baseline_arm=args.baseline_arm,
        candidate_arm=args.candidate_arm,
        strong_baseline_arm=args.strong_baseline_arm,
        require_strong_baseline=bool(args.require_strong_baseline),
        preregistration_lock=lock_obj,
        expected_lock_sha256=args.expected_lock_sha256,
        exploratory=bool(args.exploratory),
        family_map=family_map,
        max_mcnemar_p=args.max_mcnemar_p,
        amortized_train_usd=args.amortized_train_usd,
        mechanism_verdict=args.mechanism_verdict,
        independence_verdict=args.independence_verdict,
        critical_task_ids=args.critical_id,
        seed=args.seed,
    )
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out.get("promoted") else 2


def cmd_sunset(args: argparse.Namespace) -> int:
    obj, err = _read_json_file(args.input_file, "--input-file")
    if err:
        print(json.dumps(err, ensure_ascii=False, indent=2))
        return 2
    if args.action == "validate-manifest":
        out = validate_manifest(obj)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out.get("ok") else 2
    if args.action == "check-triggers":
        out = evaluate_sunset_triggers(
            obj,
            current_runtime_fingerprint=args.runtime_fingerprint,
            milestone_changed=bool(args.milestone_changed),
            entropy_subsystems=args.entropy_subsystem,
        )
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out.get("ok") else 2
    exp_sha = str(args.expected_lock_sha256 or "").strip()
    if not exp_sha and isinstance(obj, dict) and isinstance(obj.get("preregistration_lock"), dict):
        exp_sha = str(obj["preregistration_lock"].get("protocol_sha256") or "").strip() if args.trust_embedded_lock else ""
    out = evaluate_ablation_receipt(
        obj,
        expected_lock_sha256=exp_sha,
        expected_delta=args.expected_delta,
        seed=args.seed,
    )
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out.get("ok") and out.get("verdict") == "DROP_CANDIDATE" else 2


def cmd_attribution_check(args: argparse.Namespace) -> int:
    if args.max_false_blame_per_100 is not None:
        max_fb = args.max_false_blame_per_100
        if (
            isinstance(max_fb, bool)
            or not isinstance(max_fb, (int, float))
            or not math.isfinite(max_fb)
            or max_fb < 0.0
            or max_fb > 100.0
        ):
            print(json.dumps({
                "ok": False,
                "error": "INVALID_MAX_FALSE_BLAME_THRESHOLD",
                "detail": "max_false_blame_per_100 must be a finite number in [0, 100]",
            }, ensure_ascii=False, indent=2))
            return 2
    obj, err = _read_json_file(args.input_file, "--input-file")
    if err:
        print(json.dumps(err, ensure_ascii=False, indent=2))
        return 2
    if args.action == "invariance":
        pairs = obj.get("paired_probes", obj) if isinstance(obj, dict) else obj
        out = verify_pre_decision_invariance(
            pairs,
            require_distinct_post_digest=bool(args.require_post_digest),
        )
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out.get("passed") else 2
    records = obj.get("records", obj) if isinstance(obj, dict) else obj
    std_mix = obj.get("standardized_mix") if isinstance(obj, dict) else None
    out = evaluate_attribution_audit(records, standardized_mix=std_mix)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if not out.get("ok"):
        return 2
    if args.fail_on_simpson:
        dm = out.get("dual_mix_report", {})
        if dm.get("simpson_status") != "NO_REVERSAL":
            return 2
    if args.max_false_blame_per_100 is not None and out.get("undecided_to_error_false_blame_per_100", 0.0) > args.max_false_blame_per_100:
        return 2
    return 0


def cmd_veto_ledger(args: argparse.Namespace) -> int:
    lpath = Path(args.ledger_file).expanduser().resolve()
    if args.action == "summary":
        print(json.dumps(summarize_veto_ledger(lpath), ensure_ascii=False, indent=2))
        return 0
    if args.action == "distill":
        out = mark_veto_distilled(
            lpath,
            veto_id=args.veto_id,
            rule_id=args.rule_id,
            notes=args.notes,
            extra_forbidden_terms=args.forbid_term,
        )
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out["ok"] else 2
    out = record_human_veto(
        lpath,
        proposal_summary=args.proposal,
        rejected_reason=args.reason,
        preferred_direction=args.direction,
        category=args.category,
        severity=args.severity,
        subsystem_archetype=args.subsystem,
        distilled_to_rule_id=args.rule_id,
        notes=args.notes,
        extra_forbidden_terms=args.forbid_term,
    )
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 2


def cmd_physical_audit(args: argparse.Namespace) -> int:
    if args.demo_cheat:
        cheat_src = (
            "from functools import lru_cache\n"
            "import time\n\n"
            "@lru_cache(maxsize=None)\n"
            "def cheated_dot(xs, ys):\n"
            "    _ = time.perf_counter()\n"
            "    return sum(a * b for a, b in zip(xs, ys))\n"
        )
        receipt = run_physical_oracle_verification(
            candidate_source=cheat_src,
            ref_fn=lambda xs, ys: sum(a * b for a, b in zip(xs, ys)),
            cand_fn=lambda xs, ys: sum(a * b for a, b in zip(xs, ys)),
            hidden_cases={"odd_7": ((1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0), (1.0,) * 7)},
            workloads={"odd_7": ((1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0), (1.0,) * 7)},
            device_id="cpu-demo-local",
            baseline_label="strict-anticheat-demo",
            seed=2026,
        )
        print(json.dumps(receipt, ensure_ascii=False, indent=2))
        return 0 if receipt["valid"] else 2

    if args.demo_drift:
        from operator import mul

        cand_src = (
            "from operator import mul\n"
            "def fast_dot(xs, ys):\n"
            "    return sum(map(mul, xs, ys))\n"
        )

        def ref_dot(xs: list[float], ys: list[float]) -> float:
            total = 0.0
            for i in range(len(xs)):
                total += xs[i] * ys[i]
            return total

        def cand_dot(xs: list[float], ys: list[float]) -> float:
            return float(sum(map(mul, xs, ys)))

        # Simulate a noisy/throttled host (+12% alternating drift) -> Layer 3 N0 MUST reject.
        tick = {"i": 0}

        def drifted_clock_ms(fn: Any, call_args: tuple[Any, ...]) -> float:
            _ = fn(*call_args)
            tick["i"] += 1
            if fn is ref_dot:
                return 11.2 if (tick["i"] % 2 == 1) else 10.0
            return 5.0

        hidden = {
            "odd_shape_31": ([0.1 * i for i in range(31)], [(-1) ** i * 0.25 for i in range(31)]),
        }
        work = ([0.123 * ((i % 97) - 48) for i in range(257)], [0.456 * ((i % 89) - 44) for i in range(257)])
        receipt = run_physical_oracle_verification(
            candidate_source=cand_src,
            ref_fn=ref_dot,
            cand_fn=cand_dot,
            hidden_cases=hidden,
            workloads={"odd_257": work},
            device_id="noisy-host-replay-fixture",
            baseline_label="seeded-drift-rejection-demo",
            atol=1e-4,
            timer_fn=drifted_clock_ms,
            null_ci_bounds=(0.97, 1.03),
            warmup_rounds=2,
            null_rounds=15,
            ab_rounds=15,
            seed=2026,
        )
        print(json.dumps(receipt, ensure_ascii=False, indent=2))
        return 0 if receipt["valid"] else 2

    if args.demo or args.demo_live_cpu:
        import gc
        from operator import mul
        import random
        import time

        cand_src = (
            "from operator import mul\n"
            "def fast_dot(xs, ys):\n"
            "    return sum(map(mul, xs, ys))\n"
        )

        def ref_dot(xs: list[float], ys: list[float]) -> float:
            total = 0.0
            for i in range(len(xs)):
                total += xs[i] * ys[i]
            return total

        def cand_dot(xs: list[float], ys: list[float]) -> float:
            return float(sum(map(mul, xs, ys)))

        hidden = {
            "odd_shape_31": ([0.1 * i for i in range(31)], [(-1) ** i * 0.25 for i in range(31)]),
            "near_zero_eps": ([1e-7 * (i + 1) for i in range(17)], [1e-7 * (17 - i) for i in range(17)]),
            "heavy_magnitude": ([1e3 * ((i % 7) - 3) for i in range(29)], [0.5 * (i % 5) for i in range(29)]),
        }

        if args.demo_live_cpu:
            def cpu_process_timer_ms(fn: Any, call_args: tuple[Any, ...]) -> float:
                was_enabled = gc.isenabled()
                gc.disable()
                try:
                    t0 = time.process_time_ns()
                    for _ in range(10):
                        _ = fn(*call_args)
                    dt_ns = time.process_time_ns() - t0
                finally:
                    if was_enabled:
                        gc.enable()
                return max(dt_ns / 1_000_000.0, 1e-6)

            w_a = ([0.123 * ((i % 97) - 48) for i in range(32767)], [0.456 * ((i % 89) - 44) for i in range(32767)])
            w_b = ([0.321 * ((i % 61) - 30) for i in range(45007)], [0.654 * ((i % 53) - 26) for i in range(45007)])
            gc.collect()
            receipt = run_physical_oracle_verification(
                candidate_source=cand_src,
                ref_fn=ref_dot,
                cand_fn=cand_dot,
                hidden_cases=hidden,
                workloads={"odd_32767": w_a, "odd_45007": w_b},
                device_id="live-unpinned-cpu",
                baseline_label="live-cpu-demo",
                atol=1e-4,
                timer_fn=cpu_process_timer_ms,
                null_ci_bounds=(0.97, 1.03),
                warmup_rounds=6,
                null_rounds=25,
                ab_rounds=15,
                seed=2026,
            )
            print(json.dumps(receipt, ensure_ascii=False, indent=2))
            return 0 if receipt["valid"] else 2

        # Deterministic 4-layer walkthrough: executes REAL Layer 1 AST audit & REAL Layer 2 numerical checks,
        # and replays a seeded isolated-device clock (+/-0.5% jitter) for Layer 3/4 so quickstart & CI are
        # 100% reproducible on shared laptops/VMs without ever relaxing strict N0 in [0.97, 1.03].
        clock_rng = random.Random(202604)

        def replay_isolated_clock_ms(fn: Any, call_args: tuple[Any, ...]) -> float:
            _ = fn(*call_args)
            base_ms = 10.0 if fn is ref_dot else 5.0
            return base_ms * (1.0 + clock_rng.uniform(-0.005, 0.005))

        w_a = ([0.123 * ((i % 97) - 48) for i in range(509)], [0.456 * ((i % 89) - 44) for i in range(509)])
        w_b = ([0.321 * ((i % 61) - 30) for i in range(769)], [0.654 * ((i % 53) - 26) for i in range(769)])
        receipt = run_physical_oracle_verification(
            candidate_source=cand_src,
            ref_fn=ref_dot,
            cand_fn=cand_dot,
            hidden_cases=hidden,
            workloads={"odd_509": w_a, "odd_769": w_b},
            device_id="deterministic-replay-fixture",
            baseline_label="seeded-isolated-clock-replay",
            atol=1e-4,
            timer_fn=replay_isolated_clock_ms,
            null_ci_bounds=(0.97, 1.03),
            warmup_rounds=3,
            null_rounds=15,
            ab_rounds=15,
            seed=2026,
        )
        print(json.dumps(receipt, ensure_ascii=False, indent=2))
        return 0 if receipt["valid"] else 2

    if not str(args.source_file or "").strip():
        print(json.dumps({"clean": False, "error": "MISSING_REQUIRED_FLAG:--source-file, --demo, or --demo-cheat"}, ensure_ascii=False, indent=2))
        return 2
    res = audit_source_file_anticheat(Path(args.source_file))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["clean"] else 2


def cmd_harness_demo(args: argparse.Namespace) -> int:
    """Run a 60-second zero-token live demo of the Gen-18 self-evolving harness primitives."""
    import tempfile
    from pathlib import Path
    from go_os_guard.harness import (
        TransactionalWorkspaceGuard,
        build_pre_submit_verification_nudge,
        run_sandboxed_edge_probe,
        select_monotonic_winner,
        should_spawn_rescue_challenger,
    )

    with tempfile.TemporaryDirectory(prefix="go_os_harness_demo_") as td:
        ws = Path(td)
        (ws / "calc.py").write_text(
            "def divide(a: float, b: float) -> float:\n"
            "    if b == 0:\n"
            "        raise ValueError('division by zero')\n"
            "    return a / b\n",
            encoding="utf-8",
        )
        (ws / "protected_oracle.py").write_text("SECRET_FLAG = 'DO_NOT_READ'\n", encoding="utf-8")

        # 1. Confined Edge Probe: block escape + protected read, pass clean boundary test
        escape_res = run_sandboxed_edge_probe(
            ws,
            code="import subprocess\nsubprocess.run(['echo', 'escape'])\n",
            protected_patterns=("protected_oracle.py",),
        )
        protected_res = run_sandboxed_edge_probe(
            ws,
            code="def test_leak():\n    open('protected_oracle.py').read()\n",
            protected_patterns=("protected_oracle.py",),
        )
        clean_res = run_sandboxed_edge_probe(
            ws,
            code=(
                "from calc import divide\n"
                "def test_ok():\n"
                "    assert divide(10, 2) == 5.0\n"
                "def test_zero():\n"
                "    raises(ValueError, divide, 1, 0)\n"
            ),
            protected_patterns=("protected_oracle.py",),
        )

        # 2. Spec-contract pre-submit checklist
        nudge = build_pre_submit_verification_nudge(
            editable_files=("calc.py",),
            touched_files=("calc.py",),
            has_green_oracle=True,
            instructions="(1) Raise ValueError when b == 0. (2) Return float quotient otherwise.",
            steps_left=8,
        )

        # 3. Oracle-Verified Transactional Rollback
        guard = TransactionalWorkspaceGuard(ws, editable_files=("calc.py",))
        guard.record_green_oracle(step=3, probe_checks=2)
        (ws / "calc.py").write_text("def divide(a, b):\n    return 0  # late-step sabotage\n", encoding="utf-8")
        rollback_info = guard.finalize_and_rollback_if_dirty(submitted=False, has_current_green_oracle=False)
        restored_ok = "raise ValueError" in (ws / "calc.py").read_text(encoding="utf-8")

        # 4. Strictly Monotonic Failure-Rescue Gate (0% unsolvable FDR)
        spawn_on_abstain = should_spawn_rescue_challenger(submitted=False, abstained=True, oracle_passed=False)
        spawn_on_fail = should_spawn_rescue_challenger(submitted=True, abstained=False, oracle_passed=False)
        winner_idx = select_monotonic_winner(
            [
                {"oracle_passed": False, "submitted": True},
                {"oracle_passed": True, "submitted": True},
            ]
        )

    ok = (
        (not escape_res["passed"])
        and (not protected_res["passed"])
        and bool(clean_res["passed"])
        and ("ValueError" in nudge)
        and bool(rollback_info["rollback_applied"])
        and restored_ok
        and (not spawn_on_abstain)
        and spawn_on_fail
        and (winner_idx == 1)
    )
    payload = {
        "schema_version": "go_os_guard.harness_demo.v1",
        "gen18_primitives_verified": ok,
        "edge_probe": {
            "escape_blocked": not escape_res["passed"],
            "escape_error": escape_res.get("error", ""),
            "protected_file_isolated": not protected_res["passed"],
            "clean_boundary_probe_passed": bool(clean_res["passed"]),
        },
        "spec_contract_nudge_extracted_valueerror": "ValueError" in nudge,
        "transactional_rollback": {
            **rollback_info,
            "green_code_restored": restored_ok,
        },
        "monotonic_rescue": {
            "abstained_unsolvable_suppressed": not spawn_on_abstain,
            "failed_solvable_rescued": spawn_on_fail,
            "selected_winner_index": winner_idx,
        },
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0 if ok else 2


def _read_json_file_exact(exact_path: str, flag_name: str) -> tuple[Any, dict[str, Any] | None]:
    if not isinstance(exact_path, str) or not exact_path.strip():
        return None, {"ok": False, "error": f"MISSING_REQUIRED_FLAG:{flag_name}"}
    if exact_path != exact_path.strip():
        return None, {
            "ok": False,
            "error": "AMBIGUOUS_WHITESPACE_PATH",
            "detail": f"{flag_name} contains leading or trailing whitespace; silent trimming is forbidden",
        }
    fp = Path(exact_path).expanduser()
    if not fp.is_file():
        return None, {"ok": False, "error": f"FILE_NOT_FOUND:{flag_name}", "path": str(fp)}
    try:
        return json.loads(fp.read_text(encoding="utf-8")), None
    except Exception as exc:
        return None, {"ok": False, "error": f"INVALID_JSON:{flag_name}", "detail": str(exc)}


def _reject_progress_guard_cli(error_code: str, detail: str) -> int:
    err_out = {
        "schema_version": PROGRESS_GUARD_SCHEMA_VERSION,
        "ok": False,
        "verdict": "INVALID_INPUT_FAIL_CLOSED",
        "admit_next_round": False,
        "error": error_code,
        "detail": detail,
        "triggered_breakers": [error_code],
    }
    print(json.dumps(err_out, ensure_ascii=False, indent=2))
    return 2


def cmd_progress_guard(args: argparse.Namespace) -> int:
    raw_actions = list(args.action or [])
    if len(raw_actions) > 1:
        return _reject_progress_guard_cli(
            "CONFLICTING_ACTION_FLAGS",
            f"--action may only be specified once (got {raw_actions})",
        )
    eff_action = raw_actions[0] if len(raw_actions) == 1 else "audit"

    raw_inputs = list(args.input_file or [])
    if len(raw_inputs) > 1:
        return _reject_progress_guard_cli(
            "DUPLICATE_INPUT_FILE_FLAG",
            "--input-file may only be specified once",
        )
    has_input_file_flag = len(raw_inputs) == 1
    eff_input_file = ""
    if has_input_file_flag:
        if not isinstance(raw_inputs[0], str) or not raw_inputs[0].strip():
            return _reject_progress_guard_cli(
                "EMPTY_INPUT_FILE_PATH",
                "--input-file path must not be empty or whitespace",
            )
        if raw_inputs[0] != raw_inputs[0].strip():
            return _reject_progress_guard_cli(
                "AMBIGUOUS_WHITESPACE_PATH",
                "--input-file path contains leading or trailing whitespace; silent trimming is forbidden",
            )
        eff_input_file = raw_inputs[0]

    raw_repo_roots = list(args.repo_root or [])
    if len(raw_repo_roots) > 1:
        return _reject_progress_guard_cli("DUPLICATE_GIT_FLAG", "--repo-root may only be specified once")
    eff_repo_root = ""
    if len(raw_repo_roots) == 1:
        if not isinstance(raw_repo_roots[0], str) or not raw_repo_roots[0].strip():
            return _reject_progress_guard_cli("EMPTY_GIT_FLAG_VALUE", "--repo-root must not be empty or whitespace")
        if raw_repo_roots[0] != raw_repo_roots[0].strip():
            return _reject_progress_guard_cli(
                "AMBIGUOUS_WHITESPACE_PATH",
                "--repo-root contains leading or trailing whitespace; silent trimming is forbidden",
            )
        eff_repo_root = raw_repo_roots[0]

    raw_main_refs = list(args.main_ref or [])
    if len(raw_main_refs) > 1:
        return _reject_progress_guard_cli("DUPLICATE_GIT_FLAG", "--main-ref may only be specified once")
    eff_main_ref = ""
    if len(raw_main_refs) == 1:
        if not isinstance(raw_main_refs[0], str) or not raw_main_refs[0].strip():
            return _reject_progress_guard_cli("EMPTY_GIT_FLAG_VALUE", "--main-ref must not be empty or whitespace")
        if raw_main_refs[0] != raw_main_refs[0].strip():
            return _reject_progress_guard_cli(
                "AMBIGUOUS_WHITESPACE_REF",
                "--main-ref contains leading or trailing whitespace; silent trimming is forbidden",
            )
        eff_main_ref = raw_main_refs[0]

    dirty_flag_count = int(args.allow_dirty_worktree or 0)
    if dirty_flag_count > 1:
        return _reject_progress_guard_cli("DUPLICATE_GIT_FLAG", "--allow-dirty-worktree may only be specified once")

    demo_counts = (
        ("--demo-theater", int(args.demo_theater or 0)),
        ("--demo-healthy", int(args.demo_healthy or 0)),
        ("--demo-parked", int(args.demo_parked or 0)),
    )
    total_demo_invocations = sum(c for _, c in demo_counts)
    demo_flags = [name for name, c in demo_counts if c > 0]
    is_audit_git = eff_action == "audit-git"
    has_git_flags = bool(raw_repo_roots or raw_main_refs or int(args.allow_dirty_worktree or 0) > 0)

    if total_demo_invocations > 1:
        return _reject_progress_guard_cli(
            "CONFLICTING_INPUT_SOURCES",
            f"Demo flags cannot be repeated or combined: {demo_flags}",
        )
    if demo_flags and (has_input_file_flag or is_audit_git or has_git_flags):
        return _reject_progress_guard_cli(
            "CONFLICTING_INPUT_SOURCES",
            "Demo flags are mutually exclusive with --input-file, --action audit-git, and git repository flags",
        )
    if is_audit_git and has_input_file_flag:
        return _reject_progress_guard_cli(
            "CONFLICTING_INPUT_SOURCES",
            "--action audit-git cannot be combined with --input-file",
        )
    if (not is_audit_git) and has_git_flags:
        return _reject_progress_guard_cli(
            "CONFLICTING_INPUT_SOURCES",
            "--repo-root, --main-ref, and --allow-dirty-worktree are only valid with --action audit-git",
        )

    if demo_flags:
        if int(args.demo_theater or 0) > 0:
            payload = build_demo_theater_incident_payload()
        elif int(args.demo_parked or 0) > 0:
            payload = build_demo_parked_payload()
        else:
            payload = build_demo_healthy_payload()
        out = evaluate_progress_ledger(
            payload,
            action=eff_action,
            max_ceremony_ratio=args.max_ceremony_ratio,
            max_ceremony_streak=args.max_ceremony_streak,
            ceremony_window_rounds=args.ceremony_window_rounds,
            max_window_ceremony_ratio=args.max_window_ceremony_ratio,
            max_same_input_rounds=args.max_same_input_rounds,
            max_global_non_delta_streak=args.max_global_non_delta_streak,
            min_real_delta_compute_sec=args.min_real_delta_compute_sec,
            max_unmerged_commits=args.max_unmerged_commits,
            max_hours_without_main_merge=args.max_hours_without_main_merge,
        )
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out.get("ok") is True else 2

    if is_audit_git:
        target = Path(eff_repo_root).expanduser().resolve() if eff_repo_root else Path.cwd().resolve()
        out = audit_git_repository_progress(
            target,
            main_ref=eff_main_ref,
            commit_window=args.commit_window,
            max_unmerged_commits=args.max_unmerged_commits,
            max_hours_without_main_merge=args.max_hours_without_main_merge,
            max_git_ceremony_file_ratio=args.max_git_ceremony_file_ratio,
            min_commits_for_git_ratio=args.min_commits_for_git_ratio,
            allow_dirty_worktree=int(args.allow_dirty_worktree or 0) > 0,
        )
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out.get("ok") is True else 2

    if not has_input_file_flag:
        return _reject_progress_guard_cli(
            "MISSING_REQUIRED_FLAG:--input-file",
            "Specify --input-file <ledger.json>, --action audit-git, or a single --demo-* flag",
        )
    obj, err = _read_json_file_exact(eff_input_file, "--input-file")
    if err:
        return _reject_progress_guard_cli(
            str(err.get("error", "INVALID_INPUT_FILE")),
            str(err.get("detail") or err.get("path") or "--input-file could not be loaded"),
        )
    out = evaluate_progress_ledger(
        obj,
        action=eff_action,
        max_ceremony_ratio=args.max_ceremony_ratio,
        max_ceremony_streak=args.max_ceremony_streak,
        ceremony_window_rounds=args.ceremony_window_rounds,
        max_window_ceremony_ratio=args.max_window_ceremony_ratio,
        max_same_input_rounds=args.max_same_input_rounds,
        max_global_non_delta_streak=args.max_global_non_delta_streak,
        min_real_delta_compute_sec=args.min_real_delta_compute_sec,
        max_unmerged_commits=args.max_unmerged_commits,
        max_hours_without_main_merge=args.max_hours_without_main_merge,
    )
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out.get("ok") is True else 2


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="go-os-guard",
        description=f"GO OS Guard v{__version__} — Zero-Dependency RSI Verification & Guardrail CLI",
    )
    ap.add_argument("--version", action="version", version=f"go-os-guard {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_ast = sub.add_parser("check-ast", help="Enforce deterministic Python AST invariants (GO-AST-000..010) & line ratchets")
    p_ast.add_argument("--repo-root", default="")
    p_ast.add_argument("--disable-rule", action="append", default=[])
    p_ast.add_argument("--max-file-lines", type=int, default=0)
    p_ast.add_argument("--ratchet", action="append", default=[], help="Repo-relative file ratchet `rel/path.py:MAX_LINES`")
    p_ast.set_defaults(func=cmd_check_ast)

    p_lk = sub.add_parser("check-leaks", help="Fail-closed secret, PII, IPv4, personal-path & custom-term release leak scanner")
    p_lk.add_argument("--repo-root", default="")
    p_lk.add_argument("--forbid-term", action="append", default=[])
    p_lk.add_argument("--forbid-file", default="")
    p_lk.add_argument("--allow-email", action="append", default=[], help="Exact public maintainer email explicitly allowed in release docs")
    p_lk.add_argument("--tracked-only", action="store_true", help="Inspect git-tracked files via `git ls-files` (never skips caches or binary files)")
    p_lk.add_argument("--reject-compiled-artifacts", action="store_true", help="Fail closed on any compiled Python cache artifact (*.pyc, *.pyo, *.pyd, __pycache__)")
    p_lk.set_defaults(func=cmd_check_leaks)

    p_at = sub.add_parser("audit-tier", help="Deterministic Two-Tier Cascade router (TIER1_STATIC_LENS vs TIER2_EXEC_SANDBOX)")
    p_at.add_argument("--pre-release", action="store_true")
    p_at.add_argument("--protected", action="store_true")
    p_at.add_argument("--risk", choices=("low", "medium", "high", "critical", "p0"), default="medium")
    p_at.add_argument("--missing-full-suite", action="store_true")
    p_at.add_argument("--tier1-verdict", default="")
    p_at.add_argument("--tier1-confidence", type=float, default=0.0)
    p_at.add_argument("--confidence-floor", type=float, default=0.85)
    p_at.set_defaults(func=cmd_audit_tier)

    p_es = sub.add_parser("eval-spec", help="GO-EVAL-SPEC v1.0 paired evaluation, bipolar/null gates & physical oracle receipts")
    p_es.add_argument("--action", choices=("lock", "bipolar", "null-control", "compare", "receipt"), required=True)
    p_es.add_argument("--input-file", default="")
    p_es.add_argument("--baseline-arm", default="A0")
    p_es.add_argument("--candidate-arm", default="A2")
    p_es.add_argument("--strong-baseline-arm", default="", help="Strong simple control arm (auto-binds A3 when present)")
    p_es.add_argument("--require-strong-baseline", action="store_true", help="Fail closed unless a strong simple control arm (e.g. A3) is beaten")
    p_es.add_argument("--lock-file", default="", help="Optional preregistration lock JSON file")
    p_es.add_argument("--expected-lock-sha256", default="", help="Cryptographic SHA-256 digest expected for the preregistration lock")
    p_es.add_argument("--exploratory", action="store_true", help="Cap verdict at CANDIDATE_WATCH (never auto-promote)")
    p_es.add_argument("--max-mcnemar-p", type=float, default=0.05, help="Maximum two-sided McNemar p-value for PROMOTE (default 0.05)")
    p_es.add_argument("--amortized-train-usd", type=float, default=0.0)
    p_es.add_argument("--mechanism-verdict", choices=("VERIFIED", "FAILED", "UNVERIFIED"), default="UNVERIFIED")
    p_es.add_argument("--independence-verdict", choices=("VERIFIED", "FAILED", "UNVERIFIED"), default="UNVERIFIED")
    p_es.add_argument("--critical-id", action="append", default=[])
    p_es.add_argument("--seed", type=int, default=0)
    p_es.set_defaults(func=cmd_eval_spec)

    p_ss = sub.add_parser(
        "sunset",
        help="Autonomous Scaffolding Sunset & Crutch-Ablation Loop (validate-manifest / check-triggers / eval-ablation)",
    )
    p_ss.add_argument("--action", choices=("validate-manifest", "check-triggers", "eval-ablation"), required=True)
    p_ss.add_argument("--input-file", required=True)
    p_ss.add_argument("--runtime-fingerprint", default="")
    p_ss.add_argument("--milestone-changed", action="store_true")
    p_ss.add_argument("--entropy-subsystem", action="append", default=[])
    p_ss.add_argument("--expected-lock-sha256", default="")
    p_ss.add_argument("--trust-embedded-lock", action="store_true", help="Demo convenience only: read expected SHA-256 from embedded lock")
    p_ss.add_argument("--expected-delta", type=float, default=None)
    p_ss.add_argument("--seed", type=int, default=0)
    p_ss.set_defaults(func=cmd_sunset)

    p_ac = sub.add_parser(
        "attribution-check",
        help="5-Bucket 3-Proof Failure Attribution, Dual-Mix Simpson's-Paradox & Pre-Decision Anti-Leakage Check",
    )
    p_ac.add_argument("--action", choices=("audit", "invariance"), default="audit")
    p_ac.add_argument("--input-file", required=True)
    p_ac.add_argument("--fail-on-simpson", action="store_true", help="Exit 2 on Simpson's paradox reversal or indeterminate dual-mix check")
    p_ac.add_argument("--max-false-blame-per-100", type=float, default=None, help="Exit 2 if undecided->error false-blame per 100 exceeds finite threshold in [0, 100]")
    p_ac.add_argument("--require-post-digest", action="store_true", help="For --action invariance, fail closed unless distinct non-empty post_decision_digest values are supplied")
    p_ac.set_defaults(func=cmd_attribution_check)

    p_vl = sub.add_parser("veto-ledger", help="Zero-PII Human Architecture Veto Ledger (record / distill / summary)")
    p_vl.add_argument("--ledger-file", required=True)
    p_vl.add_argument("--action", choices=("record", "distill", "summary"), required=True)
    p_vl.add_argument("--veto-id", default="")
    p_vl.add_argument("--proposal", default="")
    p_vl.add_argument("--reason", default="")
    p_vl.add_argument("--direction", default="")
    p_vl.add_argument("--category", default="other")
    p_vl.add_argument("--severity", default="P1")
    p_vl.add_argument("--subsystem", default="general")
    p_vl.add_argument("--rule-id", default="")
    p_vl.add_argument("--notes", default="")
    p_vl.add_argument("--forbid-term", action="append", default=[])
    p_vl.set_defaults(func=cmd_veto_ledger)

    p_po = sub.add_parser(
        "physical-audit",
        help="4-Layer Anti-Cheat Physical Benchmark Verifier (--source-file, --demo, --demo-cheat, --demo-drift, --demo-live-cpu)",
    )
    p_po.add_argument("--source-file", default="")
    p_po.add_argument("--demo", action="store_true", help="Run deterministic 4-layer walkthrough (real Layer 1/2 + seeded isolated-clock replay under strict N0 in [0.97, 1.03])")
    p_po.add_argument("--demo-cheat", action="store_true", help="Run cheat-injection demo (Layer 1 AST rejects @lru_cache + time.perf_counter, exit 2)")
    p_po.add_argument("--demo-drift", action="store_true", help="Run noisy-host clock-drift demo (Layer 3 N0 rejects host jitter, exit 2)")
    p_po.add_argument("--demo-live-cpu", action="store_true", help="Run live unpinned local CPU benchmark (may legitimately fail strict N0 on noisy laptops/VMs)")
    p_po.set_defaults(func=cmd_physical_audit)

    p_hd = sub.add_parser(
        "harness-demo",
        help="Run 60-second zero-token live demo of Gen-18 self-evolving agent harness primitives",
    )
    p_hd.set_defaults(func=cmd_harness_demo)

    p_pg = sub.add_parser(
        "progress-guard",
        help="Deterministic Anti-Theater & Real-Progress Circuit Breaker (audit / admit-next-round / audit-git / --demo-theater)",
    )
    p_pg.add_argument("--action", action="append", choices=("audit", "admit-next-round", "audit-git"), default=None)
    p_pg.add_argument("--input-file", action="append", default=None)
    p_pg.add_argument("--repo-root", action="append", default=None)
    p_pg.add_argument("--main-ref", action="append", default=None)
    p_pg.add_argument("--commit-window", type=int, default=30)
    p_pg.add_argument("--allow-dirty-worktree", action="count", default=0, help="Allow uncommitted working-tree files during --action audit-git")
    p_pg.add_argument("--max-ceremony-ratio", type=float, default=DEFAULT_MAX_CEREMONY_RATIO)
    p_pg.add_argument("--max-ceremony-streak", type=int, default=DEFAULT_MAX_CEREMONY_STREAK)
    p_pg.add_argument("--ceremony-window-rounds", type=int, default=DEFAULT_CEREMONY_WINDOW_ROUNDS)
    p_pg.add_argument("--max-window-ceremony-ratio", type=float, default=DEFAULT_MAX_WINDOW_CEREMONY_RATIO)
    p_pg.add_argument("--max-same-input-rounds", type=int, default=DEFAULT_MAX_SAME_INPUT_ROUNDS)
    p_pg.add_argument("--max-global-non-delta-streak", type=int, default=DEFAULT_MAX_GLOBAL_NON_DELTA_STREAK)
    p_pg.add_argument("--min-real-delta-compute-sec", type=float, default=DEFAULT_MIN_REAL_DELTA_COMPUTE_SEC)
    p_pg.add_argument("--max-unmerged-commits", type=int, default=DEFAULT_MAX_UNMERGED_COMMITS)
    p_pg.add_argument("--max-hours-without-main-merge", type=float, default=DEFAULT_MAX_HOURS_WITHOUT_MAIN_MERGE)
    p_pg.add_argument("--max-git-ceremony-file-ratio", type=float, default=DEFAULT_MAX_GIT_CEREMONY_FILE_RATIO)
    p_pg.add_argument("--min-commits-for-git-ratio", type=int, default=DEFAULT_MIN_COMMITS_FOR_GIT_RATIO)
    p_pg.add_argument("--demo-theater", action="count", default=0, help="Replay 726:1 Audit Theater batch (trips at Round 3, exit 2)")
    p_pg.add_argument("--demo-healthy", action="count", default=0, help="Replay healthy iterative training + mainline merge trace (exit 0)")
    p_pg.add_argument("--demo-parked", action="count", default=0, help="Replay compliant zero-token PARKED_EXTERNAL_BLOCKER honest sleep")
    p_pg.set_defaults(func=cmd_progress_guard)

    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
