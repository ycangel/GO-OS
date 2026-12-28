"""Adversarial & Unit Regression Tests for `go-os-guard v0.8.0` Primitives.

Covers:
  1. `eval_spec` v0.8.0: SHA-256 preregistration lock verification, expected-lock tamper rejection,
     canonical A3 strong-baseline auto-bind & anti-bypass, typed-seed & model_pins parity,
     symmetric dropped-task rejection, exploratory CANDIDATE_WATCH cap, split FPR/FDR_std.
  2. `scaffolding_sunset`: manifest validation, T-RUNTIME/T-MILESTONE/T-TTL/T-ENTROPY triggers,
     whitespace-variant outcome regression, blank arm/critical-id fail-closed checks,
     anti-seed-inflation unique_solvable_tasks>=50 TOST gate, locked delta verification,
     small-sample zero-regression DROP vs VETO_KEEP, and lifecycle state transitions.
  3. `exec_verifier`: hardened `classify_probe_execution` OOM/signal/timeout/empty/probe-local NameError.
  4. `attribution_guard`: 5-bucket 3-proof classification, post_gen/post_filter split, forced-blame rate,
     Dual-Mix Simpson's paradox reversal, novel-regime isolation, and counterfactual pre-decision invariance.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from go_os_guard.attribution_guard import (
    BUCKET_INSUFFICIENT,
    BUCKET_INTERACTION,
    BUCKET_JUSTIFIED,
    BUCKET_MISSING,
    BUCKET_RANKING_ERROR,
    classify_failure_record,
    evaluate_attribution_audit,
    verify_pre_decision_invariance,
)
from go_os_guard.cli import main as cli_main
from go_os_guard.eval_spec import build_preregistration_lock, evaluate_go_eval_spec
from go_os_guard.exec_verifier import classify_probe_execution
from go_os_guard.public_leak_guard import scan_repository
from go_os_guard.scaffolding_sunset import (
    CLASS_INVARIANT,
    CLASS_SCAFFOLD,
    MANIFEST_SCHEMA_VERSION,
    advance_scaffold_state,
    evaluate_ablation_receipt,
    evaluate_sunset_triggers,
    validate_manifest,
)

FP_A = "sha256:" + "1" * 64
FP_B = "sha256:" + "2" * 64
FP_C = "sha256:" + "3" * 64


def _make_3arm_trials(n_tasks: int = 12, *, a3_matches_a2: bool = False) -> tuple[dict[str, str], list[dict]]:
    fmap = {f"T{i:02d}": f"fam_{i:02d}" for i in range(1, n_tasks + 1)}
    trials: list[dict] = []
    idx = 0
    for i in range(1, n_tasks + 1):
        tid = f"T{i:02d}"
        fam = fmap[tid]
        # A0 passes last 4; A2 passes all 12 (+8 wins, 0 losses -> McNemar p=0.007812 <= 0.05)
        a0_out = "pass" if i > 8 else "fail"
        a2_out = "pass"
        a3_out = "pass" if (a3_matches_a2 or i > 8) else "fail"
        for arm, out, fp, usd in (
            ("A0", a0_out, FP_A, 0.05),
            ("A2", a2_out, FP_B, 0.08),
            ("A3", a3_out, FP_C, 0.06),
        ):
            trials.append({
                "arm": arm,
                "task_id": tid,
                "seed": 1,
                "family_id": fam,
                "outcome": out,
                "total_usd": usd,
                "wall_s": 10.0,
                "model_fingerprint": fp,
                "interleave_order": idx,
            })
            idx += 1
    return fmap, trials


class TestV080Primitives(unittest.TestCase):
    def test_01_eval_spec_prereg_lock_and_strong_baseline_a3_gate(self) -> None:
        fmap, trials = _make_3arm_trials(12, a3_matches_a2=False)
        lock = build_preregistration_lock({
            "arms": ["A0", "A2", "A3"],
            "arm_roles": {"baseline_arm": "A0", "candidate_arm": "A2", "strong_baseline_arm": "A3"},
            "task_ids": sorted(fmap),
            "family_map": fmap,
            "seeds": [1],
            "per_task_usd_cap": 1.0,
            "per_task_wall_s": 60.0,
            "model_pins": {"A0": FP_A, "A2": FP_B, "A3": FP_C},
            "critical_task_ids": ["T09"],
            "non_inferiority_delta": 0.02,
        })
        self.assertTrue(lock["ok"], lock)
        self.assertEqual(lock["canonical_protocol"]["non_inferiority_delta"], 0.02)

        # Duplicate int/str seeds (1 vs "1") must fail closed.
        dup_seed = build_preregistration_lock({
            "arms": ["A0", "A2"],
            "task_ids": ["T01"],
            "family_map": {"T01": "F1"},
            "seeds": [1, "1"],
            "per_task_usd_cap": 1.0,
            "per_task_wall_s": 60.0,
            "model_pins": {"A0": FP_A, "A2": FP_B},
        })
        self.assertFalse(dup_seed["ok"])
        self.assertEqual(dup_seed["error"], "DUPLICATE_SEEDS")

        # Full locked 3-arm win beats both A0 and strong baseline A3 -> ADMITTED.
        res_ok = evaluate_go_eval_spec(
            trials,
            preregistration_lock=lock,
            expected_lock_sha256=lock["protocol_sha256"],
            mechanism_verdict="VERIFIED",
            independence_verdict="VERIFIED",
            seed=7,
        )
        self.assertTrue(res_ok["promoted"], res_ok)
        self.assertEqual(res_ok["strong_baseline_arm"], "A3")
        self.assertEqual(res_ok["strong_baseline_check"]["status"], "BEATS_STRONG_BASELINE")

        # Wrong expected_lock_sha256 must fail closed.
        bad_sha = evaluate_go_eval_spec(
            trials,
            preregistration_lock=lock,
            expected_lock_sha256="0" * 64,
            mechanism_verdict="VERIFIED",
            independence_verdict="VERIFIED",
        )
        self.assertFalse(bad_sha["promoted"])
        self.assertEqual(bad_sha["status"], "HOLD_EXPECTED_LOCK_SHA256_MISMATCH")

        # Tampered model_fingerprint must fail closed.
        tampered_pin = [dict(t) for t in trials]
        tampered_pin[0]["model_fingerprint"] = "sha256:" + "9" * 64
        pin_fail = evaluate_go_eval_spec(
            tampered_pin,
            preregistration_lock=lock,
            expected_lock_sha256=lock["protocol_sha256"],
            mechanism_verdict="VERIFIED",
            independence_verdict="VERIFIED",
        )
        self.assertFalse(pin_fail["promoted"])
        self.assertEqual(pin_fail["status"], "HOLD_PREREGISTRATION_MODEL_PIN_MISMATCH")

        # Symmetric task deletion (dropping T01 from all 3 arms) must fail closed against lock!
        dropped_t01 = [t for t in trials if t["task_id"] != "T01"]
        drop_fail = evaluate_go_eval_spec(
            dropped_t01,
            preregistration_lock=lock,
            expected_lock_sha256=lock["protocol_sha256"],
            mechanism_verdict="VERIFIED",
            independence_verdict="VERIFIED",
        )
        self.assertFalse(drop_fail["promoted"])
        self.assertEqual(drop_fail["status"], "HOLD_PREREGISTRATION_TASK_MISMATCH")

        # When candidate ties strong baseline A3, promotion MUST hold even if it crushed A0!
        fmap2, tied_trials = _make_3arm_trials(12, a3_matches_a2=True)
        tie_res = evaluate_go_eval_spec(
            tied_trials,
            family_map=fmap2,
            mechanism_verdict="VERIFIED",
            independence_verdict="VERIFIED",
            seed=7,
        )
        self.assertFalse(tie_res["promoted"])
        self.assertEqual(tie_res["outcome_verdict"], "HOLD_DID_NOT_BEAT_STRONG_BASELINE")

        # Attempting to bypass canonical A3 with a different strong_baseline_arm when A3 is present fails closed.
        bypass = evaluate_go_eval_spec(
            tied_trials,
            family_map=fmap2,
            strong_baseline_arm="A_STRAW",
            mechanism_verdict="VERIFIED",
            independence_verdict="VERIFIED",
        )
        self.assertEqual(bypass["status"], "HOLD_CANONICAL_A3_BYPASS")

        # Exploratory mode caps verdict at CANDIDATE_WATCH (never auto-promotes).
        exp_res = evaluate_go_eval_spec(
            trials,
            preregistration_lock=lock,
            expected_lock_sha256=lock["protocol_sha256"],
            exploratory=True,
            mechanism_verdict="VERIFIED",
            independence_verdict="VERIFIED",
            seed=7,
        )
        self.assertFalse(exp_res["promoted"])
        self.assertEqual(exp_res["outcome_verdict"], "CANDIDATE_WATCH")

    def test_02_scaffolding_sunset_adversarial_and_lifecycle(self) -> None:
        now = datetime(2026, 12, 28, 8, 0, tzinfo=timezone.utc)
        manifest = {
            "schema_version": MANIFEST_SCHEMA_VERSION,
            "core_loc": 1000,
            "entries": [
                {"scaffold_id": "INV-01", "classification": "", "loc": 50},
                {
                    "scaffold_id": "SCF-01",
                    "classification": CLASS_SCAFFOLD,
                    "state": "ACTIVE",
                    "subsystem": "planner",
                    "toggle_ref": "flag.planner_crutch",
                    "blackbox_suite_ref": "tests/test_planner.py",
                    "added_for_fingerprint": FP_A,
                    "recertified_for_fingerprint": FP_A,
                    "sunset_ttl_days": 30,
                    "last_recertified_at": (now - timedelta(days=40)).isoformat(),
                    "loc": 120,
                },
            ],
        }
        v = validate_manifest(manifest)
        self.assertTrue(v["ok"], v)
        self.assertEqual(v["invariant_count"], 1)
        self.assertEqual(v["active_scaffold_count"], 1)
        self.assertIn("UNTAGGED_DEFAULTED_INVARIANT:INV-01", v["warnings"])

        trg = evaluate_sunset_triggers(
            manifest,
            current_runtime_fingerprint=FP_B,
            milestone_changed=True,
            entropy_subsystems=["planner"],
            now=now,
        )
        self.assertTrue(trg["ok"])
        self.assertEqual(trg["triggered_count"], 1)
        self.assertEqual(set(trg["triggered"][0]["triggers"]), {"T-RUNTIME", "T-MILESTONE", "T-TTL", "T-ENTROPY"})

        # Build small-sample ablation receipt and verify whitespace-variant regression is caught!
        tids = [f"T{i:02d}" for i in range(1, 11)]
        fmap = {t: f"F{t}" for t in tids}
        lock = build_preregistration_lock({
            "arms": ["KEEP", "DROP"],
            "task_ids": tids,
            "family_map": fmap,
            "seeds": [1],
            "per_task_usd_cap": 1.0,
            "per_task_wall_s": 30.0,
            "model_pins": {"KEEP": FP_A, "DROP": FP_A},
            "non_inferiority_delta": 0.0,
        })
        self.assertTrue(lock["ok"])

        for variant in (" pass ", "pass ", " pass", "pass\n"):
            trials = []
            for t in tids:
                trials.append({"arm": "KEEP", "task_id": t, "seed": 1, "outcome": variant if t == "T01" else "pass", "model_fingerprint": FP_A})
                trials.append({"arm": "DROP", "task_id": t, "seed": 1, "outcome": "fail" if t == "T01" else "pass", "model_fingerprint": FP_A})
            rcpt = {
                "keep_arm": "KEEP",
                "drop_arm": "DROP",
                "judge_available_coverage": 1.0,
                "non_inferiority_delta": 0.0,
                "dividend": {"loc_saved": 80},
                "preregistration_lock": lock,
                "trials": trials,
            }
            out = evaluate_ablation_receipt(rcpt, expected_lock_sha256=lock["protocol_sha256"])
            self.assertEqual(out["verdict"], "KEEP_RECERTIFIED", f"Whitespace bypass on {variant!r}: {out}")
            self.assertEqual(out["mcnemar_n10"], 1)

        # Explicit blank keep_arm/drop_arm/critical_task_ids fail closed.
        for bad_patch in ({"keep_arm": "   "}, {"drop_arm": ""}, {"critical_task_ids": [""]}):
            bad_rcpt = {
                "keep_arm": "KEEP",
                "drop_arm": "DROP",
                "judge_available_coverage": 1.0,
                "non_inferiority_delta": 0.0,
                "dividend": {"loc_saved": 80},
                "preregistration_lock": lock,
                "trials": [
                    {"arm": a, "task_id": t, "seed": 1, "outcome": "pass", "model_fingerprint": FP_A}
                    for t in tids for a in ("KEEP", "DROP")
                ],
                **bad_patch,
            }
            out = evaluate_ablation_receipt(bad_rcpt, expected_lock_sha256=lock["protocol_sha256"])
            self.assertEqual(out["verdict"], "UNVERIFIABLE_HOLD", f"Failed closed check for {bad_patch}: {out}")

        # Seed inflation (10 unique tasks x 5 seeds = 50 pairs) MUST NOT unlock non-zero TOST delta!
        lock_seed_inf = build_preregistration_lock({
            "arms": ["KEEP", "DROP"],
            "task_ids": tids,
            "family_map": fmap,
            "seeds": [1, 2, 3, 4, 5],
            "per_task_usd_cap": 1.0,
            "per_task_wall_s": 30.0,
            "model_pins": {"KEEP": FP_A, "DROP": FP_A},
            "non_inferiority_delta": 0.05,
        })
        inf_rcpt = {
            "keep_arm": "KEEP",
            "drop_arm": "DROP",
            "judge_available_coverage": 1.0,
            "non_inferiority_delta": 0.05,
            "dividend": {"loc_saved": 80},
            "preregistration_lock": lock_seed_inf,
            "trials": [
                {"arm": a, "task_id": t, "seed": s, "outcome": "pass", "model_fingerprint": FP_A}
                for t in tids for s in (1, 2, 3, 4, 5) for a in ("KEEP", "DROP")
            ],
        }
        inf_out = evaluate_ablation_receipt(inf_rcpt, expected_lock_sha256=lock_seed_inf["protocol_sha256"])
        self.assertEqual(inf_out["verdict"], "UNVERIFIABLE_HOLD")
        self.assertEqual(inf_out["reason"], "SMALL_SAMPLE_REQUIRES_ZERO_DELTA")

        # Lifecycle transitions & invariant L3 protection.
        inv_blocked = advance_scaffold_state({"state": "ACTIVE", "classification": CLASS_INVARIANT}, event="ablation_complete")
        self.assertFalse(inv_blocked["ok"])
        self.assertEqual(inv_blocked["reason"], "L3_REQUIRED_FOR_INVARIANT")

        s1 = advance_scaffold_state(
            {"state": "ACTIVE", "classification": CLASS_SCAFFOLD},
            event="ablation_complete",
            ablation_result={"verdict": "DROP_CANDIDATE"},
            now=now,
        )
        self.assertEqual(s1["new_state"], "QUARANTINED")
        s2 = advance_scaffold_state(
            {"state": "QUARANTINED", "classification": CLASS_SCAFFOLD},
            event="canary_complete",
            canary_soak_hours=48.0,
            canary_soak_events=12,
            now=now,
        )
        self.assertEqual(s2["new_state"], "SUNSET_PR")
        s3 = advance_scaffold_state(
            {"state": "SUNSET_PR", "classification": CLASS_SCAFFOLD},
            event="merge_pr",
            peer_review_approved=True,
            now=now,
        )
        self.assertEqual(s3["new_state"], "RETIRED")

    def test_03_exec_verifier_hardened_probe_classification(self) -> None:
        self.assertEqual(classify_probe_execution(0, ""), "VALID_PROBE_OBSERVATION")
        self.assertEqual(classify_probe_execution(-9, ""), "SIGNAL_OR_OOM_TERMINATION")
        self.assertEqual(classify_probe_execution(137, "Killed"), "SIGNAL_OR_OOM_TERMINATION")
        self.assertEqual(classify_probe_execution(124, ""), "TIMEOUT")
        self.assertEqual(classify_probe_execution(1, "TimeoutError: deadline exceeded"), "TIMEOUT")
        self.assertEqual(classify_probe_execution(1, "   "), "INFRA_OR_EMPTY_FAILURE")
        self.assertEqual(
            classify_probe_execution(1, 'Traceback:\n  File "/tmp/probe_01.py", line 4\nNameError: name "foo" is not defined'),
            "SCRIPT_SETUP_ERROR",
        )
        self.assertEqual(
            classify_probe_execution(1, 'Traceback:\n  File "/repo/pkg/core.py", line 12\nNameError: name "bar" is not defined'),
            "RUNTIME_ERROR_OBSERVATION",
        )

    def test_04_attribution_guard_5bucket_simpson_and_anti_leakage(self) -> None:
        # 5-bucket classification checks
        self.assertEqual(classify_failure_record({"evidence_complete": False})["bucket"], BUCKET_INSUFFICIENT)
        self.assertEqual(classify_failure_record({"ego_choice_justified": True})["bucket"], BUCKET_JUSTIFIED)
        f_out = classify_failure_record({"feasible_candidates_post_gen": 4, "feasible_candidates_post_filter": 0})
        self.assertEqual(f_out["bucket"], BUCKET_MISSING)
        self.assertEqual(f_out["sub_bucket"], "filtered_out")
        g_gap = classify_failure_record({"feasible_candidates_post_gen": 0, "feasible_candidates_post_filter": 0})
        self.assertEqual(g_gap["bucket"], BUCKET_MISSING)
        self.assertEqual(g_gap["sub_bucket"], "generator_gap")
        bad_cnt = classify_failure_record({"feasible_candidates_post_gen": 1, "feasible_candidates_post_filter": 3})
        self.assertEqual(bad_cnt["bucket"], BUCKET_INSUFFICIENT)
        self.assertEqual(bad_cnt["sub_bucket"], "inconsistent_candidate_counts")
        self.assertEqual(
            classify_failure_record({
                "proof_pre_decision_state": True,
                "proof_candidate_in_pool": True,
                "proof_dominant_pre_divergence": True,
            })["bucket"],
            BUCKET_RANKING_ERROR,
        )
        self.assertEqual(
            classify_failure_record({
                "proof_pre_decision_state": True,
                "proof_candidate_in_pool": True,
                "proof_dominant_pre_divergence": False,
            })["bucket"],
            BUCKET_INTERACTION,
        )

        # Demo fixture audit: verifies filtered_out, 50/100 false blame, Simpson's paradox reversal, and novel slice isolation.
        ex_dir = Path(__file__).resolve().parent.parent / "examples"
        simp_data = json.loads((ex_dir / "attribution_simpson_demo.json").read_text(encoding="utf-8"))
        audit = evaluate_attribution_audit(simp_data["records"], standardized_mix=simp_data["standardized_mix"])
        self.assertTrue(audit["ok"], audit)
        self.assertEqual(audit["missing_candidate_breakdown"]["filtered_out"], 1)
        self.assertEqual(audit["undecided_to_error_false_blame_per_100"], 50.0)
        self.assertEqual(audit["dual_mix_report"]["actual_mix_net_delta"], 2.0)
        self.assertEqual(audit["dual_mix_report"]["standardized_mix_net_delta"], -2.0)
        self.assertTrue(audit["dual_mix_report"]["simpson_paradox_detected"])
        self.assertEqual(audit["dual_mix_report"]["novel_unresolved_strata"], {"novel_construction_zone": 1})

        # Counterfactual pre-decision invariance check: pass when invariant, fail when post-decision leaks!
        inv_ok = verify_pre_decision_invariance([{
            "case_id": "K1",
            "original": {"pre_decision_digest": "abc", "stratum": "high", "visible_candidate_ids": ["a", "b"], "selected_probe": "pool"},
            "mutated_post_decision": {"pre_decision_digest": "abc", "stratum": "high", "visible_candidate_ids": ["a", "b"], "selected_probe": "pool"},
        }])
        self.assertTrue(inv_ok["passed"])

        inv_leak = verify_pre_decision_invariance([{
            "case_id": "K2",
            "original": {"pre_decision_digest": "abc", "stratum": "low", "visible_candidate_ids": ["a", "b"], "selected_probe": "pool"},
            "mutated_post_decision": {"pre_decision_digest": "abc", "stratum": "high", "visible_candidate_ids": ["a", "b"], "selected_probe": "sim"},
        }])
        self.assertFalse(inv_leak["passed"])
        self.assertEqual(inv_leak["status"], "ANTI_LEAKAGE_VIOLATION")
        self.assertEqual(inv_leak["violations"][0]["drifted_fields"], ["stratum", "selected_probe"])
        # Empty digest or missing invariance fields must fail closed.
        self.assertFalse(verify_pre_decision_invariance([{
            "case_id": "K3",
            "original": {"pre_decision_digest": "", "stratum": "low", "visible_candidate_ids": ["a"], "selected_probe": "p"},
            "mutated_post_decision": {"pre_decision_digest": "", "stratum": "low", "visible_candidate_ids": ["a"], "selected_probe": "p"},
        }])["passed"])
        self.assertFalse(verify_pre_decision_invariance([{
            "case_id": "K4",
            "original": {"pre_decision_digest": "abc"},
            "mutated_post_decision": {"pre_decision_digest": "abc"},
        }])["passed"])

        # CLI roundtrips on all 3 new demo fixtures.
        self.assertEqual(
            cli_main(["sunset", "--action", "eval-ablation", "--input-file", str(ex_dir / "sunset_demo_drop.json"), "--trust-embedded-lock"]),
            0,
        )
        self.assertEqual(
            cli_main(["sunset", "--action", "eval-ablation", "--input-file", str(ex_dir / "sunset_demo_keep.json"), "--trust-embedded-lock"]),
            2,
        )
        self.assertEqual(
            cli_main(["attribution-check", "--action", "audit", "--input-file", str(ex_dir / "attribution_simpson_demo.json")]),
            0,
        )
        self.assertEqual(
            cli_main(["attribution-check", "--action", "audit", "--input-file", str(ex_dir / "attribution_simpson_demo.json"), "--fail-on-simpson"]),
            2,
        )

    def test_05_audit_oss_080_cache_firewall_and_attribution_adversarial(self) -> None:
        # P0-1: Synthetic compiled .pyc cache file containing a fake personal home path MUST fail closed.
        fake_path_bytes = b"/" + b"Users/" + b"alice" + b"/workspace/pkg/mod.py"
        fake_pyc = b"\xcb\x0d\x0d\x0a\x00\x00\x00\x00\x01\x02code" + fake_path_bytes + b"\x00end"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cache_dir = root / "pkg" / "__pycache__"
            cache_dir.mkdir(parents=True)
            pyc_file = cache_dir / "mod.cpython-312.pyc"
            pyc_file.write_bytes(fake_pyc)

            single_findings = scan_repository(pyc_file)
            self.assertIn("compiled_artifact", {f["rule"] for f in single_findings}, single_findings)
            self.assertIn("personal_home_path", {f["rule"] for f in single_findings}, single_findings)

            dir_findings = scan_repository(root, reject_compiled_artifacts=True)
            self.assertIn("compiled_artifact", {f["rule"] for f in dir_findings}, dir_findings)
            self.assertIn("personal_home_path", {f["rule"] for f in dir_findings}, dir_findings)
            self.assertEqual(
                cli_main(["check-leaks", "--repo-root", str(root), "--reject-compiled-artifacts"]),
                2,
            )

            # Tracked git index containing a .pyc MUST also fail closed under --tracked-only.
            subprocess.run(["git", "init", "-q"], cwd=str(root), check=True, timeout=15)
            subprocess.run(["git", "add", "-f", "pkg/__pycache__/mod.cpython-312.pyc"], cwd=str(root), check=True, timeout=15)
            tracked_findings = scan_repository(root, tracked_only=True)
            self.assertIn("compiled_artifact", {f["rule"] for f in tracked_findings}, tracked_findings)
            self.assertIn("personal_home_path", {f["rule"] for f in tracked_findings}, tracked_findings)
            self.assertEqual(cli_main(["check-leaks", "--repo-root", str(root), "--tracked-only"]), 2)

        # P0-2a: Normalized duplicate standardized_mix keys MUST fail closed; unrounded sign reversal MUST be caught.
        ab_records = [
            {"ego_choice_justified": True, "pre_decision_stratum": "a", "net_correction_delta": 1.0},
            {"ego_choice_justified": True, "pre_decision_stratum": "b", "net_correction_delta": -2.2},
        ]
        valid_rev = evaluate_attribution_audit(ab_records, standardized_mix={"a": 0.7, "b": 0.3})
        self.assertTrue(valid_rev["ok"], valid_rev)
        self.assertEqual(valid_rev["dual_mix_report"]["simpson_status"], "REVERSAL_DETECTED")
        self.assertTrue(valid_rev["dual_mix_report"]["simpson_paradox_detected"])

        dup_mix = evaluate_attribution_audit(ab_records, standardized_mix={"a": 0.1, " a ": 0.6, "b": 0.3})
        self.assertFalse(dup_mix["ok"])
        self.assertEqual(dup_mix["error"], "DUPLICATE_STANDARDIZED_STRATUM:a")

        tiny_records = [
            {"ego_choice_justified": True, "pre_decision_stratum": "a", "net_correction_delta": 1e-7},
            {"ego_choice_justified": True, "pre_decision_stratum": "b", "net_correction_delta": -2e-7},
        ]
        tiny_rev = evaluate_attribution_audit(tiny_records, standardized_mix={"a": 0.8, "b": 0.2})
        self.assertTrue(tiny_rev["ok"], tiny_rev)
        self.assertEqual(tiny_rev["dual_mix_report"]["simpson_status"], "REVERSAL_DETECTED")

        # P0-2b: Indeterminate dual-mix (missing mix, missing positive stratum, all-novel) preserves novel counts & exits 2 under --fail-on-simpson.
        with tempfile.TemporaryDirectory() as td:
            p_nomix = Path(td) / "nomix.json"
            p_nomix.write_text(json.dumps({"records": ab_records}), encoding="utf-8")
            self.assertEqual(cli_main(["attribution-check", "--action", "audit", "--input-file", str(p_nomix)]), 0)
            self.assertEqual(cli_main(["attribution-check", "--action", "audit", "--input-file", str(p_nomix), "--fail-on-simpson"]), 2)

            p_missing = Path(td) / "missing_stratum.json"
            p_missing.write_text(json.dumps({
                "standardized_mix": {"a": 0.5, "b": 0.5},
                "records": [{"ego_choice_justified": True, "pre_decision_stratum": "a", "net_correction_delta": 1.0}],
            }), encoding="utf-8")
            miss_res = evaluate_attribution_audit(
                [{"ego_choice_justified": True, "pre_decision_stratum": "a", "net_correction_delta": 1.0}],
                standardized_mix={"a": 0.5, "b": 0.5},
            )
            self.assertEqual(miss_res["dual_mix_report"]["simpson_status"], "INDETERMINATE_MISSING_STANDARDIZED_STRATA")
            self.assertEqual(miss_res["dual_mix_report"]["missing_standardized_strata"], ["b"])
            self.assertIsNone(miss_res["dual_mix_report"]["simpson_paradox_detected"])
            self.assertEqual(cli_main(["attribution-check", "--action", "audit", "--input-file", str(p_missing)]), 0)
            self.assertEqual(cli_main(["attribution-check", "--action", "audit", "--input-file", str(p_missing), "--fail-on-simpson"]), 2)

            p_all_novel = Path(td) / "all_novel.json"
            novel_payload = {
                "standardized_mix": {"a": 0.5, "b": 0.5},
                "records": [
                    {"ego_choice_justified": True, "pre_decision_stratum": "novel_zone", "net_correction_delta": 1.0},
                    {"ego_choice_justified": True, "pre_decision_stratum": "novel_zone", "net_correction_delta": 2.0},
                ],
            }
            p_all_novel.write_text(json.dumps(novel_payload), encoding="utf-8")
            novel_res = evaluate_attribution_audit(novel_payload["records"], standardized_mix=novel_payload["standardized_mix"])
            self.assertEqual(novel_res["dual_mix_report"]["simpson_status"], "INDETERMINATE_NO_COMPARABLE_RECORDS")
            self.assertEqual(novel_res["dual_mix_report"]["novel_unresolved_strata"], {"novel_zone": 2})
            self.assertEqual(novel_res["dual_mix_report"]["missing_standardized_strata"], ["a", "b"])
            self.assertEqual(cli_main(["attribution-check", "--action", "audit", "--input-file", str(p_all_novel)]), 0)
            self.assertEqual(cli_main(["attribution-check", "--action", "audit", "--input-file", str(p_all_novel), "--fail-on-simpson"]), 2)

            # Valid non-reversing dual-mix MUST pass under --fail-on-simpson (exit 0).
            p_ok = Path(td) / "no_reversal.json"
            p_ok.write_text(json.dumps({
                "standardized_mix": {"a": 0.5, "b": 0.5},
                "records": [
                    {"ego_choice_justified": True, "pre_decision_stratum": "a", "net_correction_delta": 1.0},
                    {"ego_choice_justified": True, "pre_decision_stratum": "b", "net_correction_delta": 2.0},
                ],
            }), encoding="utf-8")
            self.assertEqual(cli_main(["attribution-check", "--action", "audit", "--input-file", str(p_ok), "--fail-on-simpson"]), 0)

        # P0-2c: --max-false-blame-per-100 MUST reject nan, inf, <0, >100; accept finite [0, 100].
        ex_demo = str(Path(__file__).resolve().parent.parent / "examples" / "attribution_simpson_demo.json")
        for bad_thresh in ("nan", "inf", "-inf", "-0.1", "100.1"):
            self.assertEqual(
                cli_main(["attribution-check", "--action", "audit", "--input-file", ex_demo, f"--max-false-blame-per-100={bad_thresh}"]),
                2,
                f"Expected exit 2 for invalid threshold {bad_thresh}",
            )
        self.assertEqual(
            cli_main(["attribution-check", "--action", "audit", "--input-file", ex_demo, "--max-false-blame-per-100", "20"]),
            2,
        )
        self.assertEqual(
            cli_main(["attribution-check", "--action", "audit", "--input-file", ex_demo, "--max-false-blame-per-100", "50"]),
            0,
        )

        # P0-2d: verify_pre_decision_invariance rejects malformed empty fields, string candidates, and [1] vs [True], while allowing valid [].
        bad_empty_fields = verify_pre_decision_invariance([{
            "case_id": "BAD_EMPTY",
            "original": {"pre_decision_digest": "d1", "stratum": "", "visible_candidate_ids": "", "selected_probe": ""},
            "mutated_post_decision": {"pre_decision_digest": "d1", "stratum": "", "visible_candidate_ids": "", "selected_probe": ""},
        }])
        self.assertFalse(bad_empty_fields["passed"])
        self.assertEqual(bad_empty_fields["violations"][0]["reason"], "INVALID_INVARIANCE_FIELD")
        self.assertEqual(
            set(bad_empty_fields["violations"][0]["invalid_fields"]),
            {"stratum", "visible_candidate_ids", "selected_probe"},
        )

        bad_bool_int = verify_pre_decision_invariance([{
            "case_id": "BAD_BOOL_INT",
            "original": {"pre_decision_digest": "d1", "stratum": "s1", "visible_candidate_ids": [1], "selected_probe": "p1"},
            "mutated_post_decision": {"pre_decision_digest": "d1", "stratum": "s1", "visible_candidate_ids": [True], "selected_probe": "p1"},
        }])
        self.assertFalse(bad_bool_int["passed"])
        self.assertEqual(bad_bool_int["violations"][0]["reason"], "INVALID_INVARIANCE_FIELD")

        bad_blank_elem = verify_pre_decision_invariance([{
            "case_id": "BAD_BLANK_ELEM",
            "original": {"pre_decision_digest": "d1", "stratum": "s1", "visible_candidate_ids": ["  "], "selected_probe": "p1"},
            "mutated_post_decision": {"pre_decision_digest": "d1", "stratum": "s1", "visible_candidate_ids": ["  "], "selected_probe": "p1"},
        }])
        self.assertFalse(bad_blank_elem["passed"])

        valid_empty_set = verify_pre_decision_invariance([{
            "case_id": "VALID_EMPTY_POOL",
            "original": {"pre_decision_digest": "d1", "post_decision_digest": "post_a", "stratum": "s1", "visible_candidate_ids": [], "selected_probe": "p1"},
            "mutated_post_decision": {"pre_decision_digest": "d1", "post_decision_digest": "post_b", "stratum": "s1", "visible_candidate_ids": [], "selected_probe": "p1"},
        }], require_distinct_post_digest=True)
        self.assertTrue(valid_empty_set["passed"], valid_empty_set)
        self.assertTrue(valid_empty_set["counterfactual_digests_distinct"])

        copied_post_digest = verify_pre_decision_invariance([{
            "case_id": "COPIED_RECORD",
            "original": {"pre_decision_digest": "d1", "post_decision_digest": "same", "stratum": "s1", "visible_candidate_ids": ["c1"], "selected_probe": "p1"},
            "mutated_post_decision": {"pre_decision_digest": "d1", "post_decision_digest": "same", "stratum": "s1", "visible_candidate_ids": ["c1"], "selected_probe": "p1"},
        }])
        self.assertFalse(copied_post_digest["passed"])
        self.assertEqual(copied_post_digest["violations"][0]["reason"], "POST_DECISION_MUTATION_NOT_DISTINCT")

        missing_post_strict = verify_pre_decision_invariance([{
            "case_id": "NO_POST_STRICT",
            "original": {"pre_decision_digest": "d1", "stratum": "s1", "visible_candidate_ids": ["c1"], "selected_probe": "p1"},
            "mutated_post_decision": {"pre_decision_digest": "d1", "stratum": "s1", "visible_candidate_ids": ["c1"], "selected_probe": "p1"},
        }], require_distinct_post_digest=True)
        self.assertFalse(missing_post_strict["passed"])
        self.assertEqual(missing_post_strict["violations"][0]["reason"], "MISSING_OR_INVALID_POST_DECISION_DIGEST")

    def test_06_audit_oss_080_r2_sunset_state_machine_strict_bools_counters_and_rollback(self) -> None:
        now = datetime(2026, 12, 28, 9, 0, tzinfo=timezone.utc)
        inv_entry = {"state": "ACTIVE", "classification": CLASS_INVARIANT}
        # Strict boolean True required for human_l3_approved: False, "false", "true", 1, None MUST fail closed.
        for bad_flag in (False, "false", "true", 1, None):
            res = advance_scaffold_state(
                inv_entry,
                event="ablation_complete",
                ablation_result={"verdict": "DROP_CANDIDATE"},
                human_l3_approved=bad_flag,  # type: ignore[arg-type]
                now=now,
            )
            self.assertFalse(res["ok"], f"Unexpectedly accepted human_l3_approved={bad_flag!r}: {res}")
            self.assertEqual(res["new_state"], "ACTIVE")
            self.assertEqual(res["reason"], "L3_REQUIRED_FOR_INVARIANT")

        ok_l3 = advance_scaffold_state(
            inv_entry,
            event="ablation_complete",
            ablation_result={"verdict": "DROP_CANDIDATE"},
            human_l3_approved=True,
            now=now,
        )
        self.assertTrue(ok_l3["ok"], ok_l3)
        self.assertEqual(ok_l3["new_state"], "QUARANTINED")

        # Strict boolean True required for peer_review_approved on merge_pr.
        pr_entry = {"state": "SUNSET_PR", "classification": CLASS_SCAFFOLD}
        for bad_flag in (False, "false", "true", 1, None):
            res = advance_scaffold_state(
                pr_entry,
                event="merge_pr",
                peer_review_approved=bad_flag,  # type: ignore[arg-type]
                now=now,
            )
            self.assertFalse(res["ok"], f"Unexpectedly accepted peer_review_approved={bad_flag!r}: {res}")
            self.assertEqual(res["new_state"], "SUNSET_PR")
            self.assertEqual(res["reason"], "PEER_REVIEW_REQUIRED")

        ok_merge = advance_scaffold_state(pr_entry, event="merge_pr", peer_review_approved=True, now=now)
        self.assertTrue(ok_merge["ok"], ok_merge)
        self.assertEqual(ok_merge["new_state"], "RETIRED")

        # Canary counters: reject negative/float/string/bool/None for regressions & events, and <=0/non-int for min_soak_events.
        q_entry = {"state": "QUARANTINED", "classification": CLASS_SCAFFOLD}
        bad_counter_kwargs = [
            {"canary_p0_regressions": -1},
            {"canary_p0_regressions": 1.5},
            {"canary_p0_regressions": "0"},
            {"canary_p0_regressions": True},
            {"canary_p0_regressions": None},
            {"canary_soak_events": -1},
            {"canary_soak_events": 12.5},
            {"canary_soak_events": "12"},
            {"canary_soak_events": True},
            {"canary_soak_events": None},
            {"min_soak_events": 0},
            {"min_soak_events": -2},
            {"min_soak_events": 1.5},
            {"min_soak_events": "1"},
            {"min_soak_events": False},
            {"min_soak_events": None},
        ]
        for kw in bad_counter_kwargs:
            params: dict[str, object] = {
                "canary_soak_hours": 48.0,
                "canary_soak_events": 12,
                "canary_p0_regressions": 0,
                "min_soak_hours": 24.0,
                "min_soak_events": 10,
                **kw,
            }
            res = advance_scaffold_state(q_entry, event="canary_complete", now=now, **params)  # type: ignore[arg-type]
            self.assertFalse(res["ok"], f"Unexpectedly accepted counter {kw}: {res}")
            self.assertEqual(res["new_state"], "QUARANTINED")
            self.assertEqual(res["reason"], "INVALID_SOAK_COUNTER")

        # Positive P0 regression emits consistent rollback recommendation matching docs.
        rb = advance_scaffold_state(
            q_entry,
            event="canary_complete",
            canary_soak_hours=48.0,
            canary_soak_events=12,
            canary_p0_regressions=1,
            now=now,
        )
        self.assertTrue(rb["ok"], rb)
        self.assertEqual(rb["new_state"], "KEEP_RECERTIFIED")
        self.assertEqual(rb["reason"], "CANARY_P0_ROLLBACK")
        self.assertIs(rb["rollback_required"], True)

        # Clean canary soak advances to SUNSET_PR with rollback_required=False.
        ok_soak = advance_scaffold_state(
            q_entry,
            event="canary_complete",
            canary_soak_hours=48.0,
            canary_soak_events=12,
            canary_p0_regressions=0,
            now=now,
        )
        self.assertTrue(ok_soak["ok"], ok_soak)
        self.assertEqual(ok_soak["new_state"], "SUNSET_PR")
        self.assertEqual(ok_soak["reason"], "CANARY_SOAK_PASSED")
        self.assertIs(ok_soak["rollback_required"], False)


if __name__ == "__main__":
    unittest.main()
