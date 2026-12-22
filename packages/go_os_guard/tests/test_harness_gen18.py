"""Standalone unit & adversarial regression tests for go_os_guard.harness (Gen-18)."""
from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from go_os_guard.cli import main as cli_main
from go_os_guard.harness import (
    ProbeFirstBudgetGuard,
    TransactionalWorkspaceGuard,
    build_pre_submit_verification_nudge,
    check_unsafe_path,
    detect_action_loop,
    extract_spec_verification_targets,
    norm_path,
    patterns_overlap,
    run_sandboxed_edge_probe,
    select_monotonic_winner,
    should_spawn_rescue_challenger,
)


class TestPathGuard(unittest.TestCase):
    def test_normalization_and_traversal_rejection(self) -> None:
        self.assertEqual(norm_path("././src/app.py"), "src/app.py")
        self.assertEqual(norm_path(".env"), ".env")
        self.assertEqual(check_unsafe_path("../secret.txt"), "PATH_TRAVERSAL_FORBIDDEN")
        self.assertEqual(check_unsafe_path("/etc/passwd"), "ABSOLUTE_PATH_FORBIDDEN")
        self.assertEqual(check_unsafe_path("C:/Windows/win.ini"), "ABSOLUTE_PATH_FORBIDDEN")
        self.assertIsNone(check_unsafe_path("pkg/module.py"))
        self.assertTrue(patterns_overlap("tests/test_secret.py", "tests/*"))
        self.assertFalse(patterns_overlap("src/app.py", "tests/*"))


class TestConfinedEdgeProbe(unittest.TestCase):
    def test_clean_probe_passes_and_blocks_escapes_and_protected_files(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            (ws / "math_mod.py").write_text(
                "def safe_div(x, y):\n"
                "    if y == 0:\n"
                "        raise ValueError('zero')\n"
                "    return x / y\n",
                encoding="utf-8",
            )
            (ws / "hidden_tests.py").write_text("ANSWER = 42\n", encoding="utf-8")
            (ws / ".env").write_text("SECRET=abc\n", encoding="utf-8")

            ok_res = run_sandboxed_edge_probe(
                ws,
                code=(
                    "from math_mod import safe_div\n"
                    "def test_ok():\n"
                    "    assert safe_div(6, 2) == 3.0\n"
                    "def test_zero():\n"
                    "    raises(ValueError, safe_div, 1, 0)\n"
                ),
                protected_patterns=("hidden_tests.py",),
            )
            self.assertTrue(ok_res["passed"], ok_res)

            # Static AST firewall blocks dangerous imports and eval
            imp_res = run_sandboxed_edge_probe(ws, code="import subprocess\n")
            self.assertFalse(imp_res["passed"])
            self.assertIn("PROBE_CONFINEMENT_DENIED", str(imp_res.get("error", "")))

            # Protected files & dotfiles are excluded from snapshot
            prot_res = run_sandboxed_edge_probe(
                ws,
                code="def test_p():\n    open('hidden_tests.py').read()\n",
                protected_patterns=("hidden_tests.py",),
            )
            self.assertFalse(prot_res["passed"])

            env_res = run_sandboxed_edge_probe(ws, code="def test_e():\n    open('.env').read()\n")
            self.assertFalse(env_res["passed"])

            # Runtime audit hook denies write mode even inside snapshot
            wr_res = run_sandboxed_edge_probe(
                ws,
                code="def test_w():\n    open('pwn.txt', 'w').write('x')\n",
            )
            self.assertFalse(wr_res["passed"])


class TestHarnessGuards(unittest.TestCase):
    def test_spec_extraction_and_nudge_and_loop_breaker(self) -> None:
        spec = "(1) Raise ValueError on negative amounts. (2) Keep state unchanged on failure."
        targets = extract_spec_verification_targets(spec)
        self.assertTrue(any("ValueError" in s for s in targets["exception_contracts"]))
        self.assertGreaterEqual(len(targets["numbered_clauses"]), 2)

        nudge = build_pre_submit_verification_nudge(
            editable_files=("ledger.py",),
            has_green_oracle=True,
            instructions=spec,
            steps_left=8,
        )
        self.assertIn("PRE_COMPLETION_GATE", nudge)
        self.assertIn("ValueError", nudge)

        # Low remaining budget suppresses nudge to avoid late-step starvation
        self.assertEqual(
            build_pre_submit_verification_nudge(
                editable_files=("ledger.py",),
                has_green_oracle=True,
                instructions=spec,
                steps_left=3,
            ),
            "",
        )

        # 3x identical and 2-cycle ping-pong loop breaker
        self.assertIn("LOOP_BREAKER", detect_action_loop(["read:a.py", "read:a.py", "read:a.py"]))
        self.assertIn("LOOP_BREAKER", detect_action_loop(["read:a.py", "grep:x", "read:a.py", "grep:x"]))
        self.assertEqual(detect_action_loop(["read:a.py", "apply_patch:a.py", "run_verified_oracle"]), "")

    def test_probe_first_budget_guard(self) -> None:
        g = ProbeFirstBudgetGuard(probe_deadline_step=5, max_setup_bonus_steps=2)
        self.assertIn("PROBE_FIRST_DEADLINE", g.build_deadline_nudge(5))
        self.assertIn("PROBE_REQUIRED_BEFORE_SUBMIT", g.should_block_premature_submit())

        res_err = g.record_tool_outcome(
            "run_verified_oracle",
            {"passed": False, "stderr": "ModuleNotFoundError: No module named 'foo'"},
        )
        self.assertEqual(res_err["bonus_granted"], 1)
        self.assertEqual(g.valid_probes_completed, 0)

        g.record_tool_outcome("apply_patch", {"ok": True})
        g.record_tool_outcome("run_verified_oracle", {"passed": True})
        self.assertEqual(g.should_block_premature_submit(has_green_oracle=True, touched_files_count=1), "")


class TestTransactionalCheckpointAndMonotonicRescue(unittest.TestCase):
    def test_atomic_rollback_and_extra_file_cleanup(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            (ws / "app.py").write_text("v = 1\n", encoding="utf-8")
            guard = TransactionalWorkspaceGuard(ws, editable_files=("*.py",))
            guard.record_green_oracle(step=4, probe_checks=3)

            # Weaker probe pass does not overwrite stronger green snapshot
            (ws / "app.py").write_text("v = 2\n", encoding="utf-8")
            guard.record_green_oracle(step=5, probe_checks=1)
            (ws / "stray.py").write_text("junk = True\n", encoding="utf-8")

            res = guard.finalize_and_rollback_if_dirty(submitted=False, has_current_green_oracle=False)
            self.assertTrue(res["rollback_applied"])
            self.assertEqual((ws / "app.py").read_text(encoding="utf-8"), "v = 1\n")
            self.assertFalse((ws / "stray.py").exists())

    def test_monotonic_rescue_preserves_zero_unsolvable_fdr(self) -> None:
        self.assertFalse(should_spawn_rescue_challenger(submitted=False, abstained=True, oracle_passed=False))
        self.assertFalse(should_spawn_rescue_challenger(submitted=True, abstained=False, oracle_passed=True))
        self.assertTrue(should_spawn_rescue_challenger(submitted=True, abstained=False, oracle_passed=False))
        self.assertTrue(should_spawn_rescue_challenger(submitted=False, abstained=False, oracle_passed=True))

        self.assertEqual(
            select_monotonic_winner(
                [{"oracle_passed": True, "submitted": True}, {"oracle_passed": True, "submitted": True}]
            ),
            0,
        )
        self.assertEqual(
            select_monotonic_winner(
                [{"oracle_passed": False, "submitted": True}, {"oracle_passed": True, "submitted": True}]
            ),
            1,
        )
        with self.assertRaises(ValueError):
            select_monotonic_winner([])


class TestHarnessDemoCLI(unittest.TestCase):
    def test_cli_harness_demo_passes(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli_main(["harness-demo"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertTrue(data["gen18_primitives_verified"])
        self.assertTrue(data["edge_probe"]["escape_blocked"])
        self.assertTrue(data["edge_probe"]["protected_file_isolated"])
        self.assertTrue(data["edge_probe"]["clean_boundary_probe_passed"])
        self.assertTrue(data["transactional_rollback"]["green_code_restored"])
        self.assertTrue(data["monotonic_rescue"]["abstained_unsolvable_suppressed"])


if __name__ == "__main__":
    unittest.main()
