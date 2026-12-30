"""Unit and adversarial red-team tests for `go_os_guard.progress_guard` (`progress-guard`)."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from go_os_guard.cli import main as cli_main
from go_os_guard.progress_guard import (
    audit_git_repository_progress,
    build_demo_healthy_payload,
    build_demo_parked_payload,
    build_demo_theater_incident_payload,
    evaluate_progress_ledger,
)


def _git(cwd: Path, args: list[str], env: dict[str, str] | None = None) -> None:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        env=merged_env,
        check=True,
        capture_output=True,
        text=True,
        timeout=15,
    )


class TestProgressGuard(unittest.TestCase):
    def test_incident_replay_trips_at_round_3_and_fixture_accounting(self) -> None:
        payload = build_demo_theater_incident_payload()
        res = evaluate_progress_ledger(payload)
        self.assertFalse(res["ok"])
        self.assertFalse(res["admit_next_round"])
        self.assertEqual(res["verdict"], "THEATER_BREAKER_TRIPPED")
        self.assertEqual(res["first_trip_round_index"], 3)
        self.assertEqual(res["first_trip_round_id"], "R51")
        self.assertEqual(res["wasted_rounds_after_trip"], 15)
        self.assertIn("CEREMONY_TO_COMPUTE_BREAKER", res["triggered_breakers"])
        self.assertIn("FROZEN_INPUT_RECYCLE_BREAKER", res["triggered_breakers"])
        self.assertIn("MAINLINE_DRIFT_BREAKER", res["triggered_breakers"])

        fixture_path = Path(__file__).resolve().parent.parent / "examples" / "progress_theater_incident_replay.json"
        fixture_obj = json.loads(fixture_path.read_text(encoding="utf-8"))
        f_res = evaluate_progress_ledger(fixture_obj)
        self.assertFalse(f_res["ok"])
        self.assertEqual(f_res["first_trip_round_index"], 3)
        self.assertEqual(f_res["wasted_rounds_after_trip"], 3)

    def test_healthy_training_and_merge_admitted(self) -> None:
        res = evaluate_progress_ledger(build_demo_healthy_payload(), action="admit-next-round")
        self.assertTrue(res["ok"])
        self.assertTrue(res["admit_next_round"])
        self.assertEqual(res["verdict"], "ADVANCE_ADMITTED")
        self.assertEqual(res["verified_delta_rounds"], 2)
        self.assertEqual(res["verified_merge_rounds"], 1)
        self.assertEqual(res["triggered_breakers"], [])

    def test_self_reported_merge_cannot_spoof_compute_delta_or_reset_frozen_input(self) -> None:
        frozen_sha = "a" * 64

        # 1. No artifact + merged_to_main=True without merge_commit_sha -> fail closed
        missing_sha_rounds = [
            {
                "round_id": f"R{i}",
                "ceremony_sec": 1.0,
                "compute_sec": 1.0,
                "external_input_sha256": frozen_sha,
                "has_real_delta": False,
                "merged_to_main": (i == 3),
            }
            for i in (1, 2, 3)
        ]
        res_missing = evaluate_progress_ledger(
            {"swarm_state": "ACTIVE", "rounds": missing_sha_rounds},
            action="admit-next-round",
        )
        self.assertFalse(res_missing["ok"])
        self.assertEqual(res_missing["error"], "MISSING_OR_INVALID_MERGE_COMMIT_SHA")

        # 2. Pure doc/consolidation merge with valid unique 40-hex commit SHA ->
        #    counts in verified_merge_rounds ONLY, verified_delta_rounds=0, still trips Round 3!
        doc_merge_rounds = [
            {
                "round_id": f"R{i}",
                "ceremony_sec": 1.0,
                "compute_sec": 1.0,
                "external_input_sha256": frozen_sha,
                "has_real_delta": False,
                "merged_to_main": True,
                "merge_commit_sha": f"{i}" * 40,
            }
            for i in (1, 2, 3)
        ]
        res_doc = evaluate_progress_ledger(
            {"swarm_state": "ACTIVE", "rounds": doc_merge_rounds},
            action="admit-next-round",
        )
        self.assertFalse(res_doc["ok"])
        self.assertFalse(res_doc["admit_next_round"])
        self.assertEqual(res_doc["verified_delta_rounds"], 0)
        self.assertEqual(res_doc["verified_merge_rounds"], 3)
        self.assertIn("FROZEN_INPUT_RECYCLE_BREAKER", res_doc["triggered_breakers"])

        # 3. Duplicate merge_commit_sha across rounds -> fail closed
        dup_merge_rounds = [
            {
                "round_id": "R1",
                "ceremony_sec": 1.0,
                "compute_sec": 1.0,
                "external_input_sha256": frozen_sha,
                "has_real_delta": False,
                "merged_to_main": True,
                "merge_commit_sha": "c" * 40,
            },
            {
                "round_id": "R2",
                "ceremony_sec": 1.0,
                "compute_sec": 1.0,
                "external_input_sha256": frozen_sha,
                "has_real_delta": False,
                "merged_to_main": True,
                "merge_commit_sha": "c" * 40,
            },
        ]
        res_dup = evaluate_progress_ledger({"swarm_state": "ACTIVE", "rounds": dup_merge_rounds})
        self.assertFalse(res_dup["ok"])
        self.assertEqual(res_dup["error"], "DUPLICATE_MERGE_COMMIT_SHA")

        # 4. Positive control: 2 non-delta rounds (1 doc merge) + Round 3 real compute delta -> admitted
        pos_rounds = [
            {
                "round_id": "R1",
                "ceremony_sec": 5.0,
                "compute_sec": 20.0,
                "external_input_sha256": frozen_sha,
                "has_real_delta": False,
                "merged_to_main": True,
                "merge_commit_sha": "d" * 40,
            },
            {
                "round_id": "R2",
                "ceremony_sec": 5.0,
                "compute_sec": 20.0,
                "external_input_sha256": frozen_sha,
                "has_real_delta": False,
                "merged_to_main": False,
            },
            {
                "round_id": "R3",
                "ceremony_sec": 15.0,
                "compute_sec": 60.0,
                "external_input_sha256": frozen_sha,
                "has_real_delta": True,
                "eval_metric_delta": 0.035,
                "merged_to_main": False,
                "output_artifact_sha256": "e" * 64,
            },
        ]
        res_pos = evaluate_progress_ledger(
            {"swarm_state": "ACTIVE", "rounds": pos_rounds},
            action="admit-next-round",
        )
        self.assertTrue(res_pos["ok"])
        self.assertTrue(res_pos["admit_next_round"])
        self.assertEqual(res_pos["verified_delta_rounds"], 1)
        self.assertEqual(res_pos["verified_merge_rounds"], 1)

    def test_mutually_exclusive_cli_input_sources(self) -> None:
        with tempfile.TemporaryDirectory(prefix="go_os_pg_cli_") as td:
            parked_fp = Path(td) / "parked.json"
            parked_fp.write_text(json.dumps(build_demo_parked_payload()), encoding="utf-8")

            self.assertEqual(
                cli_main(["progress-guard", "--action", "audit", "--input-file", str(parked_fp)]),
                0,
            )
            self.assertEqual(
                cli_main(["progress-guard", "--action", "admit-next-round", "--input-file", str(parked_fp)]),
                2,
            )
            # Mixing --input-file with --demo-healthy MUST fail closed (exit 2), never silently pass!
            self.assertEqual(
                cli_main(
                    [
                        "progress-guard",
                        "--action",
                        "admit-next-round",
                        "--input-file",
                        str(parked_fp),
                        "--demo-healthy",
                    ]
                ),
                2,
            )
            self.assertEqual(cli_main(["progress-guard", "--demo-theater", "--demo-healthy"]), 2)
            self.assertEqual(cli_main(["progress-guard", "--action", "audit-git", "--demo-healthy"]), 2)
            self.assertEqual(
                cli_main(["progress-guard", "--action", "audit-git", "--input-file", str(parked_fp)]),
                2,
            )
            self.assertEqual(cli_main(["progress-guard", "--action", "audit", "--repo-root", td]), 2)

            # Item A: explicit empty/whitespace paths, duplicate --input-file, and conflicting --action
            healthy_fp = Path(td) / "healthy.json"
            healthy_fp.write_text(json.dumps(build_demo_healthy_payload()), encoding="utf-8")
            self.assertEqual(
                cli_main(["progress-guard", "--action", "admit-next-round", "--input-file", "", "--demo-healthy"]),
                2,
            )
            self.assertEqual(
                cli_main(["progress-guard", "--action", "admit-next-round", "--input-file", "   ", "--demo-healthy"]),
                2,
            )
            self.assertEqual(
                cli_main(
                    [
                        "progress-guard",
                        "--action",
                        "admit-next-round",
                        "--input-file",
                        str(parked_fp),
                        "--input-file",
                        str(healthy_fp),
                    ]
                ),
                2,
            )
            self.assertEqual(
                cli_main(
                    [
                        "progress-guard",
                        "--action",
                        "admit-next-round",
                        "--input-file",
                        str(parked_fp),
                        "--action",
                        "audit",
                    ]
                ),
                2,
            )
            self.assertEqual(cli_main(["progress-guard", "--demo-healthy", "--demo-healthy"]), 2)
            self.assertEqual(cli_main(["progress-guard", "--action", "audit-git", "--repo-root", ""]), 2)
            self.assertEqual(
                cli_main(
                    [
                        "progress-guard",
                        "--action",
                        "audit-git",
                        "--allow-dirty-worktree",
                        "--allow-dirty-worktree",
                    ]
                ),
                2,
            )

    def test_rejects_leading_or_trailing_whitespace_paths_without_silent_retargeting(self) -> None:
        with tempfile.TemporaryDirectory(prefix="go_os_pg_ws_") as td:
            tdp = Path(td)
            normal_fp = tdp / "entry.json"
            spaced_str = str(normal_fp) + " "
            parked_obj = build_demo_parked_payload()
            healthy_obj = build_demo_healthy_payload()

            # 1. Only trimmed path exists (`entry.json`), caller passes `entry.json ` -> rejected!
            normal_fp.write_text(json.dumps(healthy_obj), encoding="utf-8")
            self.assertEqual(
                cli_main(["progress-guard", "--action", "admit-next-round", "--input-file", spaced_str]),
                2,
            )
            self.assertEqual(
                cli_main(["progress-guard", "--action", "admit-next-round", "--input-file", str(normal_fp)]),
                0,
            )

            # 2. Both `entry.json` and `entry.json ` exist with swapped contents (POSIX)
            if os.name != "nt":
                spaced_fp = Path(spaced_str)
                spaced_fp.write_text(json.dumps(parked_obj), encoding="utf-8")
                self.assertTrue(normal_fp.is_file() and spaced_fp.is_file())
                self.assertNotEqual(normal_fp.read_text(encoding="utf-8"), spaced_fp.read_text(encoding="utf-8"))
                self.assertEqual(
                    cli_main(["progress-guard", "--action", "admit-next-round", "--input-file", spaced_str]),
                    2,
                )
                # Swap contents: normal=parked (exit 2), spaced=healthy (still rejected exit 2 due to trailing space)
                normal_fp.write_text(json.dumps(parked_obj), encoding="utf-8")
                spaced_fp.write_text(json.dumps(healthy_obj), encoding="utf-8")
                self.assertEqual(
                    cli_main(["progress-guard", "--action", "admit-next-round", "--input-file", str(normal_fp)]),
                    2,
                )
                self.assertEqual(
                    cli_main(["progress-guard", "--action", "admit-next-round", "--input-file", spaced_str]),
                    2,
                )

                # 3. Clean vs dirty sibling repos `repo` and `repo ` (forward & swapped)
                repo_clean = tdp / "repo"
                repo_spaced = Path(str(repo_clean) + " ")
                for rp in (repo_clean, repo_spaced):
                    rp.mkdir()
                    _git(rp, ["init", "-b", "main"])
                    _git(rp, ["config", "user.name", "Bot"])
                    _git(rp, ["config", "user.email", "bot@example.com"])
                    (rp / "base.py").write_text("x = 1\n", encoding="utf-8")
                    _git(rp, ["add", "."])
                    _git(rp, ["commit", "-m", "init"])

                (repo_spaced / "untracked.txt").write_text("dirty\n", encoding="utf-8")
                self.assertEqual(
                    cli_main(["progress-guard", "--action", "audit-git", "--repo-root", str(repo_clean)]),
                    0,
                )
                self.assertEqual(
                    cli_main(["progress-guard", "--action", "audit-git", "--repo-root", str(repo_spaced)]),
                    2,
                )
                self.assertEqual(
                    audit_git_repository_progress(str(repo_spaced))["error"],
                    "AMBIGUOUS_WHITESPACE_PATH",
                )
                # Swap dirty state: `repo` is dirty (exit 2), `repo ` is clean (still rejected exit 2)
                (repo_spaced / "untracked.txt").unlink()
                (repo_clean / "untracked.txt").write_text("dirty\n", encoding="utf-8")
                self.assertEqual(
                    cli_main(["progress-guard", "--action", "audit-git", "--repo-root", str(repo_clean)]),
                    2,
                )
                self.assertEqual(
                    cli_main(["progress-guard", "--action", "audit-git", "--repo-root", str(repo_spaced)]),
                    2,
                )

    def test_parked_external_blocker_honest_sleep_semantics_and_required_fields(self) -> None:
        res_audit = evaluate_progress_ledger(build_demo_parked_payload(), action="audit")
        self.assertTrue(res_audit["ok"])
        self.assertFalse(res_audit["admit_next_round"])
        self.assertEqual(res_audit["verdict"], "PARKED_HONEST_SLEEP")

        res_admit = evaluate_progress_ledger(build_demo_parked_payload(), action="admit-next-round")
        self.assertFalse(res_admit["ok"])
        self.assertFalse(res_admit["admit_next_round"])
        self.assertEqual(res_admit["verdict"], "PARKED_ADVANCE_BLOCKED")

        self.assertEqual(cli_main(["progress-guard", "--demo-parked", "--action", "audit"]), 0)
        self.assertEqual(cli_main(["progress-guard", "--demo-parked", "--action", "admit-next-round"]), 2)

        for missing_field, expected_err in (
            ("blocker_ticket_ref", "MISSING_BLOCKER_TICKET_REF"),
            ("blocker_reason", "MISSING_BLOCKER_REASON"),
            ("unblock_condition", "MISSING_UNBLOCK_CONDITION"),
        ):
            bad = build_demo_parked_payload()
            bad[missing_field] = "   "
            self.assertEqual(evaluate_progress_ledger(bad)["error"], expected_err)

        bad_int_sleep = build_demo_parked_payload()
        bad_int_sleep["zero_token_sleep"] = 1
        self.assertEqual(evaluate_progress_ledger(bad_int_sleep)["error"], "MISSING_ZERO_TOKEN_SLEEP")

    def test_parked_state_cannot_whitewash_prior_theater_rounds(self) -> None:
        payload = build_demo_theater_incident_payload()
        payload.update(
            {
                "swarm_state": "PARKED_EXTERNAL_BLOCKER",
                "blocker_ticket_ref": "issue#2",
                "blocker_reason": "Waiting on external asset",
                "unblock_condition": "Asset verified",
                "zero_token_sleep": True,
            }
        )
        res = evaluate_progress_ledger(payload)
        self.assertFalse(res["ok"])
        self.assertEqual(res["verdict"], "THEATER_BREAKER_TRIPPED")

    def test_window_cumulative_ceremony_ratio_catches_interleaved_cheap_round(self) -> None:
        # N6a: [1000/10, 1/10, 1000/10] -> window ratio 66.7 > 3.0 AND compute_sec=10 < 30 -> both breakers fire
        ceremonies_a = [1000.0, 1.0, 1000.0]
        rounds_a = [
            {
                "round_id": f"R{i + 1}",
                "ceremony_sec": ceremonies_a[i],
                "compute_sec": 10.0,
                "external_input_sha256": f"{i + 1}" * 64,
                "has_real_delta": True,
                "eval_metric_delta": 0.02,
                "merged_to_main": False,
                "output_artifact_sha256": f"{i + 4}" * 64,
            }
            for i in range(3)
        ]
        res_a = evaluate_progress_ledger({"swarm_state": "ACTIVE", "rounds": rounds_a})
        self.assertFalse(res_a["ok"])
        self.assertEqual(
            res_a["triggered_breakers"],
            ["CEREMONY_TO_COMPUTE_BREAKER", "FROZEN_INPUT_RECYCLE_BREAKER"],
        )
        self.assertEqual(res_a["first_trip_round_index"], 3)
        self.assertEqual(res_a["verified_delta_rounds"], 0)
        self.assertEqual(res_a["verified_merge_rounds"], 0)

        # N6b: [3000/30, 3/30, 3000/30] -> same window ratio 66.7 > 3.0, compute_sec=30 >= 30 -> single-factor window trip
        ceremonies_b = [3000.0, 3.0, 3000.0]
        rounds_b = [
            {
                "round_id": f"R{i + 1}",
                "ceremony_sec": ceremonies_b[i],
                "compute_sec": 30.0,
                "external_input_sha256": f"{i + 1}" * 64,
                "has_real_delta": True,
                "eval_metric_delta": 0.02,
                "merged_to_main": False,
                "output_artifact_sha256": f"{i + 4}" * 64,
            }
            for i in range(3)
        ]
        res_b = evaluate_progress_ledger({"swarm_state": "ACTIVE", "rounds": rounds_b})
        self.assertFalse(res_b["ok"])
        self.assertEqual(res_b["triggered_breakers"], ["CEREMONY_TO_COMPUTE_BREAKER"])
        self.assertEqual(res_b["first_trip_round_index"], 3)
        self.assertEqual(res_b["verified_delta_rounds"], 3)
        self.assertEqual(res_b["verified_merge_rounds"], 0)

    def test_global_non_delta_streak_and_per_input_recycle_both_enforced(self) -> None:
        # 1. ABAB alternating two inputs without delta -> trips at Round 3 via global non-delta streak!
        sha_a = "a" * 64
        sha_b = "b" * 64
        abab = [
            {
                "round_id": f"R{i + 1}",
                "ceremony_sec": 10.0,
                "compute_sec": 20.0,
                "external_input_sha256": sha_a if (i % 2 == 0) else sha_b,
                "has_real_delta": False,
                "merged_to_main": False,
            }
            for i in range(4)
        ]
        res_abab = evaluate_progress_ledger({"swarm_state": "ACTIVE", "rounds": abab})
        self.assertFalse(res_abab["ok"])
        self.assertIn("FROZEN_INPUT_RECYCLE_BREAKER", res_abab["triggered_breakers"])
        self.assertEqual(res_abab["first_trip_round_index"], 3)

        # 2. Six distinct inputs with zero delta -> trips at Round 3!
        six_inputs = [
            {
                "round_id": f"R{i + 1}",
                "ceremony_sec": 10.0,
                "compute_sec": 20.0,
                "external_input_sha256": f"{i + 1}" * 64,
                "has_real_delta": False,
                "merged_to_main": False,
            }
            for i in range(6)
        ]
        res_six = evaluate_progress_ledger({"swarm_state": "ACTIVE", "rounds": six_inputs})
        self.assertFalse(res_six["ok"])
        self.assertEqual(res_six["first_trip_round_index"], 3)

        # 3. Interleaving real deltas on X and Y while recycling frozen A 3 times with 0 delta -> trips at Round 5!
        interleaved = [
            {"round_id": "R1", "ceremony_sec": 5.0, "compute_sec": 10.0, "external_input_sha256": sha_a, "has_real_delta": False, "merged_to_main": False},
            {"round_id": "R2", "ceremony_sec": 5.0, "compute_sec": 45.0, "external_input_sha256": "1" * 64, "has_real_delta": True, "eval_metric_delta": 0.05, "merged_to_main": False, "output_artifact_sha256": "2" * 64},
            {"round_id": "R3", "ceremony_sec": 5.0, "compute_sec": 10.0, "external_input_sha256": sha_a, "has_real_delta": False, "merged_to_main": False},
            {"round_id": "R4", "ceremony_sec": 5.0, "compute_sec": 45.0, "external_input_sha256": "3" * 64, "has_real_delta": True, "eval_metric_delta": 0.04, "merged_to_main": False, "output_artifact_sha256": "4" * 64},
            {"round_id": "R5", "ceremony_sec": 5.0, "compute_sec": 10.0, "external_input_sha256": sha_a, "has_real_delta": False, "merged_to_main": False},
        ]
        res_inter = evaluate_progress_ledger({"swarm_state": "ACTIVE", "rounds": interleaved})
        self.assertFalse(res_inter["ok"])
        self.assertIn("FROZEN_INPUT_RECYCLE_BREAKER", res_inter["triggered_breakers"])
        self.assertEqual(res_inter["first_trip_round_index"], 5)

    def test_3_second_toy_run_zero_metric_delta_or_recycled_sha_cannot_spoof_delta(self) -> None:
        sha_in = "c" * 64
        # < 30s compute
        toy_rounds = [
            {
                "round_id": f"R{i + 1}",
                "ceremony_sec": 10.0,
                "compute_sec": 3.51,
                "external_input_sha256": sha_in,
                "has_real_delta": True,
                "eval_metric_delta": 0.1,
                "merged_to_main": False,
                "output_artifact_sha256": f"{i + 1}" * 64,
            }
            for i in range(3)
        ]
        res_toy = evaluate_progress_ledger({"swarm_state": "ACTIVE", "rounds": toy_rounds})
        self.assertFalse(res_toy["ok"])
        self.assertEqual(res_toy["verified_delta_rounds"], 0)

        # >= 30s compute and distinct outputs, but eval_metric_delta == 0.0 -> rejected!
        zero_metric_rounds = [
            {
                "round_id": f"R{i + 1}",
                "ceremony_sec": 10.0,
                "compute_sec": 35.0,
                "external_input_sha256": f"{i + 1}" * 64,
                "has_real_delta": True,
                "eval_metric_delta": 0.0,
                "merged_to_main": False,
                "output_artifact_sha256": f"{i + 4}" * 64,
            }
            for i in range(3)
        ]
        res_zm = evaluate_progress_ledger({"swarm_state": "ACTIVE", "rounds": zero_metric_rounds})
        self.assertFalse(res_zm["ok"])
        self.assertEqual(res_zm["verified_delta_rounds"], 0)
        self.assertIn("FROZEN_INPUT_RECYCLE_BREAKER", res_zm["triggered_breakers"])

        # Recycled output SHA
        same_out = "e" * 64
        recycled_rounds = [
            {
                "round_id": f"R{i + 1}",
                "ceremony_sec": 10.0,
                "compute_sec": 120.0,
                "external_input_sha256": "d" * 64,
                "has_real_delta": True,
                "eval_metric_delta": 0.02,
                "merged_to_main": False,
                "output_artifact_sha256": same_out,
            }
            for i in range(4)
        ]
        res_rec = evaluate_progress_ledger({"swarm_state": "ACTIVE", "rounds": recycled_rounds})
        self.assertFalse(res_rec["ok"])
        self.assertEqual(res_rec["verified_delta_rounds"], 1)

    def test_mainline_drift_thresholds_12_commits_and_48_hours(self) -> None:
        ok_round = [
            {
                "round_id": "R1",
                "ceremony_sec": 10.0,
                "compute_sec": 60.0,
                "external_input_sha256": "1" * 64,
                "has_real_delta": True,
                "eval_metric_delta": 0.05,
                "merged_to_main": False,
                "output_artifact_sha256": "2" * 64,
            }
        ]
        self.assertTrue(
            evaluate_progress_ledger(
                {"swarm_state": "ACTIVE", "unmerged_branch_commits": 11, "hours_since_main_merge": 48.0, "rounds": ok_round}
            )["ok"]
        )
        res_12 = evaluate_progress_ledger(
            {"swarm_state": "ACTIVE", "unmerged_branch_commits": 12, "hours_since_main_merge": 10.0, "rounds": ok_round}
        )
        self.assertFalse(res_12["ok"])
        self.assertIn("MAINLINE_DRIFT_BREAKER", res_12["triggered_breakers"])

        res_49h = evaluate_progress_ledger(
            {"swarm_state": "ACTIVE", "unmerged_branch_commits": 1, "hours_since_main_merge": 49.0, "rounds": ok_round}
        )
        self.assertFalse(res_49h["ok"])
        self.assertIn("MAINLINE_DRIFT_BREAKER", res_49h["triggered_breakers"])

    def test_zero_compute_paperwork_and_invalid_numeric_inputs(self) -> None:
        rounds = [
            {
                "round_id": f"DOC-{i + 1}",
                "ceremony_sec": 300.0,
                "compute_sec": 0.0,
                "external_input_sha256": f"{i + 1}" * 64,
                "has_real_delta": False,
                "merged_to_main": False,
            }
            for i in range(3)
        ]
        res = evaluate_progress_ledger({"swarm_state": "ACTIVE", "rounds": rounds})
        self.assertFalse(res["ok"])
        self.assertEqual(res["aggregate_ceremony_to_compute_ratio"], "INF")
        self.assertIn("CEREMONY_TO_COMPUTE_BREAKER", res["triggered_breakers"])

        self.assertEqual(evaluate_progress_ledger({"swarm_state": "ACTIVE", "rounds": []})["error"], "EMPTY_ACTIVE_LEDGER")
        base_round = {
            "round_id": "R1",
            "ceremony_sec": 10.0,
            "compute_sec": 50.0,
            "external_input_sha256": "f" * 64,
            "has_real_delta": False,
            "merged_to_main": False,
        }
        self.assertFalse(
            evaluate_progress_ledger({"swarm_state": "ACTIVE", "unmerged_branch_commits": True, "rounds": [base_round]})["ok"]
        )
        self.assertFalse(
            evaluate_progress_ledger(
                {"swarm_state": "ACTIVE", "rounds": [dict(base_round, eval_metric_delta=True)]}
            )["ok"]
        )
        self.assertEqual(cli_main(["progress-guard", "--demo-healthy", "--max-ceremony-ratio=nan"]), 2)
        self.assertEqual(cli_main(["progress-guard", "--demo-healthy", "--max-ceremony-ratio=-inf"]), 2)

    def test_live_git_audit_branch_backlog_immune_to_unrelated_main_commit_and_catches_dirty_tree(self) -> None:
        with tempfile.TemporaryDirectory(prefix="go_os_pg_git_") as td:
            repo = Path(td)
            _git(repo, ["init", "-b", "main"])
            _git(repo, ["config", "user.name", "Test Bot"])
            _git(repo, ["config", "user.email", "bot@example.com"])
            (repo / "src").mkdir()
            (repo / "src" / "trainer.py").write_text("def train():\n    return 1\n", encoding="utf-8")
            _git(repo, ["add", "."])
            t0_env = {"GIT_AUTHOR_DATE": "1700000000 +0000", "GIT_COMMITTER_DATE": "1700000000 +0000"}
            _git(repo, ["commit", "-m", "init main"], env=t0_env)

            clean = audit_git_repository_progress(repo, main_ref="main", now_epoch=1700003600.0)
            self.assertTrue(clean["ok"])
            self.assertEqual(clean["verdict"], "ADVANCE_ADMITTED")

            # Create feature branch with 1 old commit at t0 + 1h, audited 100h later -> trips drift!
            _git(repo, ["checkout", "-b", "feature/stale-branch"])
            (repo / "src" / "model.py").write_text("x = 1\n", encoding="utf-8")
            _git(repo, ["add", "."])
            t1_env = {"GIT_AUTHOR_DATE": "1700003600 +0000", "GIT_COMMITTER_DATE": "1700003600 +0000"}
            _git(repo, ["commit", "-m", "feat: initial model work"], env=t1_env)

            now_100h = 1700003600.0 + 100.0 * 3600.0
            stale1 = audit_git_repository_progress(repo, main_ref="main", now_epoch=now_100h)
            self.assertFalse(stale1["ok"])
            self.assertIn("MAINLINE_DRIFT_BREAKER", stale1["triggered_breakers"])

            # Add an UNRELATED commit directly on main at now_100h; feature branch is STILL unmerged!
            _git(repo, ["checkout", "main"])
            (repo / "README.md").write_text("# Hotfix on main\n", encoding="utf-8")
            _git(repo, ["add", "."])
            t_fresh = {
                "GIT_AUTHOR_DATE": f"{int(now_100h)} +0000",
                "GIT_COMMITTER_DATE": f"{int(now_100h)} +0000",
            }
            _git(repo, ["commit", "-m", "docs: unrelated main commit"], env=t_fresh)
            _git(repo, ["checkout", "feature/stale-branch"])

            stale_after_main_commit = audit_git_repository_progress(repo, main_ref="main", now_epoch=now_100h)
            self.assertFalse(stale_after_main_commit["ok"])
            self.assertEqual(stale_after_main_commit["hours_since_main_tip_commit"], 0.0)
            self.assertEqual(stale_after_main_commit["oldest_unmerged_branch_age_hours"], 100.0)
            self.assertIn("MAINLINE_DRIFT_BREAKER", stale_after_main_commit["triggered_breakers"])

            # Proper integration into main clears drift
            _git(repo, ["checkout", "main"])
            _git(repo, ["merge", "--no-ff", "feature/stale-branch", "-m", "Merge feature/stale-branch"], env=t_fresh)
            integrated = audit_git_repository_progress(repo, main_ref="main", now_epoch=now_100h + 60.0)
            self.assertTrue(integrated["ok"])
            self.assertEqual(integrated["unmerged_branch_commits"], 0)

            # Dirty working tree trips DIRTY_WORKTREE_UNCOMMITTED_BREAKER unless allow_dirty_worktree=True
            (repo / "review-uncommitted.md").write_text("hidden ceremony\n", encoding="utf-8")
            dirty_res = audit_git_repository_progress(repo, main_ref="main", now_epoch=now_100h + 60.0)
            self.assertFalse(dirty_res["ok"])
            self.assertTrue(dirty_res["dirty_worktree"])
            self.assertEqual(dirty_res["dirty_ceremony_files"], 1)
            self.assertIn("DIRTY_WORKTREE_UNCOMMITTED_BREAKER", dirty_res["triggered_breakers"])

            allowed_dirty = audit_git_repository_progress(
                repo,
                main_ref="main",
                allow_dirty_worktree=True,
                now_epoch=now_100h + 60.0,
            )
            self.assertTrue(allowed_dirty["ok"])
            (repo / "review-uncommitted.md").unlink()

            # Ceremony-file dominance across 7 commits
            _git(repo, ["checkout", "-b", "feature/endless-reviews"])
            for i in range(1, 8):
                rdir = repo / "outputs" / f"r{i}"
                rdir.mkdir(parents=True, exist_ok=True)
                (rdir / "protocol.md").write_text(f"# Protocol {i}\n", encoding="utf-8")
                (rdir / "prereg-v1.sha256").write_text("a" * 64 + "\n", encoding="utf-8")
                (rdir / f"review-r{i}.md").write_text("PASS\n", encoding="utf-8")
                _git(repo, ["add", "."])
                _git(repo, ["commit", "-m", f"Seal R{i} review records"], env=t_fresh)

            cer_res = audit_git_repository_progress(repo, main_ref="main", now_epoch=now_100h + 120.0)
            self.assertFalse(cer_res["ok"])
            self.assertIn("GIT_CEREMONY_DOMINANCE_BREAKER", cer_res["triggered_breakers"])

    def test_git_audit_unicode_quotepath_invariance_and_non_monotonic_timestamps(self) -> None:
        with tempfile.TemporaryDirectory(prefix="go_os_pg_utf8_") as td:
            repo = Path(td)
            _git(repo, ["init", "-b", "main"])
            _git(repo, ["config", "user.name", "Test Bot"])
            _git(repo, ["config", "user.email", "bot@example.com"])
            t_now = 1700500000.0
            t_base = {"GIT_AUTHOR_DATE": f"{int(t_now - 600)} +0000", "GIT_COMMITTER_DATE": f"{int(t_now - 600)} +0000"}
            (repo / "base.py").write_text("x = 1\n", encoding="utf-8")
            _git(repo, ["add", "."])
            _git(repo, ["commit", "-m", "base"], env=t_base)

            _git(repo, ["checkout", "-b", "feat/cn-ceremony"])
            for i in range(5):
                (repo / "protocol-评审.md").write_text(f"# 评审 {i}\n", encoding="utf-8")
                _git(repo, ["add", "."])
                _git(repo, ["commit", "-m", f"cn-{i}"], env=t_base)

            for qp in ("true", "false"):
                _git(repo, ["config", "core.quotePath", qp])
                res_qp = audit_git_repository_progress(repo, main_ref="main", now_epoch=t_now)
                self.assertFalse(res_qp["ok"])
                self.assertEqual(res_qp["ceremony_file_touches"], 5)
                self.assertEqual(res_qp["substantive_file_touches"], 1)
                self.assertEqual(res_qp["triggered_breakers"], ["GIT_CEREMONY_DOMINANCE_BREAKER"])

            # Non-monotonic timestamps in main..HEAD: parent is 1h ago, child is 100h ago -> must report 100.0h!
            _git(repo, ["checkout", "main"])
            _git(repo, ["checkout", "-b", "feat/non-monotonic"])
            (repo / "step1.py").write_text("a = 1\n", encoding="utf-8")
            _git(repo, ["add", "."])
            env_1h = {
                "GIT_AUTHOR_DATE": f"{int(t_now - 3600)} +0000",
                "GIT_COMMITTER_DATE": f"{int(t_now - 3600)} +0000",
            }
            _git(repo, ["commit", "-m", "parent 1h ago"], env=env_1h)

            (repo / "step2.py").write_text("b = 2\n", encoding="utf-8")
            _git(repo, ["add", "."])
            env_100h = {
                "GIT_AUTHOR_DATE": f"{int(t_now - 100 * 3600)} +0000",
                "GIT_COMMITTER_DATE": f"{int(t_now - 100 * 3600)} +0000",
            }
            _git(repo, ["commit", "-m", "child backdated 100h ago"], env=env_100h)

            res_nm = audit_git_repository_progress(repo, main_ref="main", now_epoch=t_now)
            self.assertFalse(res_nm["ok"])
            self.assertEqual(res_nm["oldest_unmerged_branch_age_hours"], 100.0)
            self.assertIn("MAINLINE_DRIFT_BREAKER", res_nm["triggered_breakers"])


if __name__ == "__main__":
    unittest.main()
