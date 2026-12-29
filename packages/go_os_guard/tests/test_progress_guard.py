"""Unit and adversarial red-team tests for `go_os_guard.progress_guard` (`progress-guard`)."""
from __future__ import annotations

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
    def test_incident_replay_trips_at_round_3(self) -> None:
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

    def test_healthy_training_and_merge_admitted(self) -> None:
        res = evaluate_progress_ledger(build_demo_healthy_payload())
        self.assertTrue(res["ok"])
        self.assertTrue(res["admit_next_round"])
        self.assertEqual(res["verdict"], "ADVANCE_ADMITTED")
        self.assertEqual(res["verified_delta_rounds"], 2)
        self.assertEqual(res["triggered_breakers"], [])

    def test_parked_external_blocker_honest_sleep_semantics(self) -> None:
        res = evaluate_progress_ledger(build_demo_parked_payload())
        self.assertTrue(res["ok"])
        self.assertFalse(res["admit_next_round"])
        self.assertEqual(res["verdict"], "PARKED_HONEST_SLEEP")
        self.assertEqual(cli_main(["progress-guard", "--demo-parked", "--action", "audit"]), 0)
        self.assertEqual(cli_main(["progress-guard", "--demo-parked", "--action", "admit-next-round"]), 2)

    def test_parked_state_rejects_missing_ticket_or_non_bool_sleep(self) -> None:
        bad_no_ticket = {
            "swarm_state": "PARKED_EXTERNAL_BLOCKER",
            "blocker_ticket_ref": "   ",
            "zero_token_sleep": True,
            "rounds": [],
        }
        self.assertEqual(evaluate_progress_ledger(bad_no_ticket)["error"], "MISSING_BLOCKER_TICKET_REF")

        bad_int_sleep = {
            "swarm_state": "PARKED_EXTERNAL_BLOCKER",
            "blocker_ticket_ref": "issue#9",
            "zero_token_sleep": 1,
            "rounds": [],
        }
        self.assertEqual(evaluate_progress_ledger(bad_int_sleep)["error"], "MISSING_ZERO_TOKEN_SLEEP")

    def test_parked_state_cannot_whitewash_prior_theater_rounds(self) -> None:
        payload = build_demo_theater_incident_payload()
        payload["swarm_state"] = "PARKED_EXTERNAL_BLOCKER"
        payload["blocker_ticket_ref"] = "issue#2"
        payload["zero_token_sleep"] = True
        res = evaluate_progress_ledger(payload)
        self.assertFalse(res["ok"])
        self.assertEqual(res["verdict"], "THEATER_BREAKER_TRIPPED")

    def test_ab_ping_pong_between_two_frozen_inputs_still_trips(self) -> None:
        sha_a = "a" * 64
        sha_b = "b" * 64
        rounds = [
            {
                "round_id": f"R{i + 1}",
                "ceremony_sec": 20.0,
                "compute_sec": 20.0,
                "external_input_sha256": sha_a if (i % 2 == 0) else sha_b,
                "has_real_delta": False,
                "merged_to_main": False,
            }
            for i in range(5)
        ]
        res = evaluate_progress_ledger({"swarm_state": "ACTIVE", "rounds": rounds})
        self.assertFalse(res["ok"])
        self.assertIn("FROZEN_INPUT_RECYCLE_BREAKER", res["triggered_breakers"])
        self.assertEqual(res["first_trip_round_index"], 5)

    def test_3_second_toy_run_cannot_spoof_real_delta(self) -> None:
        sha_in = "c" * 64
        rounds = [
            {
                "round_id": f"R{i + 1}",
                "ceremony_sec": 10.0,
                "compute_sec": 3.51,
                "external_input_sha256": sha_in,
                "has_real_delta": True,
                "merged_to_main": False,
                "output_artifact_sha256": f"{i + 1}" * 64,
            }
            for i in range(3)
        ]
        res = evaluate_progress_ledger({"swarm_state": "ACTIVE", "rounds": rounds})
        self.assertFalse(res["ok"])
        self.assertEqual(res["verified_delta_rounds"], 0)
        self.assertIn("FROZEN_INPUT_RECYCLE_BREAKER", res["triggered_breakers"])

    def test_recycled_output_artifact_sha_cannot_spoof_real_delta(self) -> None:
        sha_in = "d" * 64
        same_out = "e" * 64
        rounds = [
            {
                "round_id": f"R{i + 1}",
                "ceremony_sec": 10.0,
                "compute_sec": 120.0,
                "external_input_sha256": sha_in,
                "has_real_delta": True,
                "merged_to_main": False,
                "output_artifact_sha256": same_out,
            }
            for i in range(4)
        ]
        res = evaluate_progress_ledger({"swarm_state": "ACTIVE", "rounds": rounds})
        self.assertFalse(res["ok"])
        self.assertEqual(res["verified_delta_rounds"], 1)
        self.assertIn("FROZEN_INPUT_RECYCLE_BREAKER", res["triggered_breakers"])

    def test_zero_compute_paperwork_trips_ceremony_breaker(self) -> None:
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

    def test_rejects_nan_inf_bool_and_empty_active_ledger(self) -> None:
        self.assertEqual(evaluate_progress_ledger({"swarm_state": "ACTIVE", "rounds": []})["error"], "EMPTY_ACTIVE_LEDGER")
        base_round = {
            "round_id": "R1",
            "ceremony_sec": 10.0,
            "compute_sec": 50.0,
            "external_input_sha256": "f" * 64,
            "has_real_delta": False,
            "merged_to_main": False,
        }
        bad_bool = {"swarm_state": "ACTIVE", "unmerged_branch_commits": True, "rounds": [base_round]}
        self.assertFalse(evaluate_progress_ledger(bad_bool)["ok"])

        bad_nan_round = dict(base_round, ceremony_sec=float("nan"))
        self.assertFalse(evaluate_progress_ledger({"swarm_state": "ACTIVE", "rounds": [bad_nan_round]})["ok"])

        self.assertEqual(cli_main(["progress-guard", "--demo-healthy", "--max-ceremony-ratio=nan"]), 2)
        self.assertEqual(cli_main(["progress-guard", "--demo-healthy", "--max-ceremony-ratio=-inf"]), 2)
        self.assertEqual(cli_main(["progress-guard", "--demo-theater"]), 2)
        self.assertEqual(cli_main(["progress-guard", "--demo-healthy"]), 0)

    def test_live_git_repository_audit_catches_ceremony_and_drift(self) -> None:
        with tempfile.TemporaryDirectory(prefix="go_os_pg_git_") as td:
            repo = Path(td)
            _git(repo, ["init", "-b", "main"])
            _git(repo, ["config", "user.name", "Test Bot"])
            _git(repo, ["config", "user.email", "bot@example.com"])
            (repo / "src").mkdir()
            (repo / "src" / "trainer.py").write_text("def train():\n    return 1\n", encoding="utf-8")
            _git(repo, ["add", "."])
            old_env = {"GIT_AUTHOR_DATE": "1700000000 +0000", "GIT_COMMITTER_DATE": "1700000000 +0000"}
            _git(repo, ["commit", "-m", "init main"], env=old_env)

            # Healthy state right on main
            clean = audit_git_repository_progress(repo, main_ref="main", now_epoch=1700003600.0)
            self.assertTrue(clean["ok"])
            self.assertEqual(clean["verdict"], "ADVANCE_ADMITTED")

            # Switch to feature branch and pile up 7 pure ceremony commits 100h after main
            _git(repo, ["checkout", "-b", "feature/endless-reviews"])
            for i in range(1, 8):
                rdir = repo / "outputs" / f"r{i}"
                rdir.mkdir(parents=True, exist_ok=True)
                (rdir / "protocol.md").write_text(f"# Protocol {i}\n", encoding="utf-8")
                (rdir / "prereg-v1.sha256").write_text("a" * 64 + "\n", encoding="utf-8")
                (rdir / f"review-r{i}.md").write_text("PASS\n", encoding="utf-8")
                _git(repo, ["add", "."])
                _git(repo, ["commit", "-m", f"Seal R{i} review records"])

            tripped = audit_git_repository_progress(
                repo,
                main_ref="main",
                now_epoch=1700000000.0 + 100.0 * 3600.0,
            )
            self.assertFalse(tripped["ok"])
            self.assertEqual(tripped["verdict"], "THEATER_BREAKER_TRIPPED")
            self.assertIn("MAINLINE_DRIFT_BREAKER", tripped["triggered_breakers"])
            self.assertIn("GIT_CEREMONY_DOMINANCE_BREAKER", tripped["triggered_breakers"])
            self.assertEqual(
                cli_main(["progress-guard", "--action", "audit-git", "--repo-root", str(repo), "--main-ref", "main"]),
                2,
            )


if __name__ == "__main__":
    unittest.main()
