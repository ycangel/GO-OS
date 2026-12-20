"""Comprehensive Unit & Adversarial Regression Tests for `go-os-guard` (Zero Third-Party Deps)."""
from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import unittest

from go_os_guard.ast_guard import scan_repository_ast, scan_source
from go_os_guard.cli import main as cli_main
from go_os_guard.eval_spec import (
    build_preregistration_lock,
    evaluate_go_eval_spec,
    evaluate_null_negative_control,
    evaluate_pre_race_bipolar_gate,
    validate_physical_oracle_receipt,
)
from go_os_guard.exec_verifier import (
    SandboxedExecToolkit,
    _extract_verdict_json,
    classify_probe_execution,
    decide_audit_tier,
    export_zero_git_snapshot,
    run_executable_verifier,
)
from go_os_guard.physical_oracle import (
    audit_candidate_source_anticheat,
    audit_source_file_anticheat,
    run_physical_oracle_verification,
    verify_hidden_distributions,
)
from go_os_guard.public_leak_guard import scan_repository, scan_text
from go_os_guard.veto_ledger import mark_veto_distilled, record_human_veto, summarize_veto_ledger


class TestGoOsGuardKit(unittest.TestCase):
    def test_01_ast_guard_catches_all_11_rules_and_rejects_unjustified_noqa(self) -> None:
        syn = scan_source("def broken(:\n    pass\n", "broken.py")
        self.assertEqual([f.rule_id for f in syn], ["GO-AST-000"])

        bad_src = """
import json, subprocess, sys, urllib.request, unittest.mock as mock, requests, httpx

def bad_defaults(items=[]):
    try:
        subprocess.run(["echo", "hi"])
        subprocess.run(f"echo {items}", shell=True, timeout=5)
        subprocess.run(args=items, shell=True, timeout=5)
    except (Exception, ValueError):
        pass
    if "/tmp/a" not in sys.path:
        sys.path.insert(0, "/tmp/a")
    return json.dumps({"k": items})[:10]

def validate_token(x):
    try:
        return bool(x)
    except RuntimeError:
        if True:
            return True
    return False

def probe_http(url, key):
    requests.get(url, headers={"Authorization": f"Bearer {key}"}, timeout=5)
    hdrs = {"Authorization": f"Bearer {key}"}
    httpx.post(url, headers=hdrs, timeout=5)
    req = urllib.request.Request(url, headers={"x-api-key": key})
    return urllib.request.urlopen(req, timeout=5)

def check_budget_limit(v, strict: bool = False):
    note = "isfinite"
    return float(v) > 0

def bad_mock():
    return mock.patch("os.path.exists")

def bare_noqa_attempt():
    try:
        1 / 0
    except Exception:  # noqa: GO-AST-001
        pass
"""
        findings = scan_source(bad_src, "bad.py")
        rule_ids = {f.rule_id for f in findings}
        for idx in range(1, 11):
            rid = f"GO-AST-{idx:03d}"
            self.assertIn(rid, rule_ids, f"Missing {rid}; got {sorted(rule_ids)}")
        self.assertEqual(sum(1 for f in findings if f.rule_id == "GO-AST-001"), 2)
        self.assertEqual(sum(1 for f in findings if f.rule_id == "GO-AST-005"), 2)
        self.assertEqual(sum(1 for f in findings if f.rule_id == "GO-AST-007"), 3)

    def test_02_ast_guard_clean_code_repo_relative_ratchets_and_fail_closed_targets(self) -> None:
        clean_src = """
import json, math, subprocess, sys, urllib.request, unittest.mock as mock, requests

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **kw):
        return None

def good_fn(items=None):
    data = list(items or [])
    subprocess.run(["echo", "ok"], timeout=10, check=True)
    try:
        int("x")
    except ValueError:
        data.append("fallback")
    try:
        1 / 0
    except Exception:  # noqa: GO-AST-001 -- deliberate best-effort cleanup in test
        pass
    sys.path = [p for p in sys.path if p != "/tmp/a"]
    sys.path.insert(0, "/tmp/a")
    return json.dumps({"ok": True, "items": data[:5]})

def validate_token(x):
    try:
        return bool(x)
    except RuntimeError:
        return False

def probe_http(url, key):
    hdrs = {"Authorization": f"Bearer {key}"}
    requests.get(url, headers=hdrs, allow_redirects=False, timeout=5)
    opener = urllib.request.build_opener(_NoRedirect)
    req = urllib.request.Request(url, headers={"x-api-key": key})
    return opener.open(req, timeout=5)

def check_budget_limit(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError("bad")
    out = float(v)
    if not math.isfinite(out):
        raise ValueError("non-finite")
    return out > 0

def good_mock():
    return mock.patch("os.path.exists", autospec=True)
"""
        self.assertEqual(scan_source(clean_src, "clean.py"), [])

        pkg_root = Path(__file__).resolve().parent.parent
        self.assertTrue(scan_repository_ast([pkg_root / "go_os_guard", pkg_root / "tests"], max_file_lines=1500)["clean"])

        # Deliberate demo fixture MUST catch all 9 real AI-coding-agent failure rules.
        buggy_demo = scan_repository_ast([pkg_root / "examples" / "buggy_agent_snippet.py"])
        self.assertFalse(buggy_demo["clean"])
        demo_rules = {f["rule_id"] for f in buggy_demo["findings"]}
        for expected in (
            "GO-AST-001", "GO-AST-002", "GO-AST-003", "GO-AST-005",
            "GO-AST-006", "GO-AST-007", "GO-AST-008", "GO-AST-009", "GO-AST-010",
        ):
            self.assertIn(expected, demo_rules, f"Demo fixture missing {expected}: {sorted(demo_rules)}")

        miss = scan_repository_ast([Path("/nonexistent_go_os_ast_target_xyz")])
        self.assertFalse(miss["clean"])
        self.assertEqual(miss["findings"][0]["rule_id"], "GO-AST-TARGET-MISSING")

        with tempfile.TemporaryDirectory() as td:
            emp = scan_repository_ast([Path(td)])
            self.assertFalse(emp["clean"])
            self.assertEqual(emp["findings"][0]["rule_id"], "GO-AST-NO-FILES-SCANNED")

            fake_repo = Path(td) / "repo"
            (fake_repo / "pkg_b").mkdir(parents=True)
            (fake_repo / "pkg_b" / "legacy.py").write_text("x = 1\n" * 1600, encoding="utf-8")
            outside = Path(td) / "outside.py"
            outside.write_text("def broken(:\n    pass\n", encoding="utf-8")
            (fake_repo / "pkg_b" / "escape.py").symlink_to(outside)

            rep = scan_repository_ast([fake_repo], max_file_lines=1500, ratcheted_line_caps={"pkg_a/legacy.py": 1650})
            self.assertFalse(rep["clean"])
            self.assertEqual(rep["scanned_files"], 1)
            self.assertEqual(rep["findings"][0]["rule_id"], "GO-AST-LINE-CAP")

    def test_03_exec_verifier_security_sandboxing_and_fail_closed_invariants(self) -> None:
        self.assertFalse(
            decide_audit_tier(risk_tier="low", tier1_result={"verdict": "ADMIT_APPROVE", "confidence": 0.95})["escalate_to_exec"]
        )
        for bad_risk in ("high", "critical", "p0", "unknown", ""):
            self.assertTrue(
                decide_audit_tier(risk_tier=bad_risk, tier1_result={"verdict": "ADMIT_APPROVE", "confidence": 0.99})["escalate_to_exec"]
            )
        for bad_conf in (float("nan"), float("inf"), True, False, "0.99", -0.1, 1.5):
            r = decide_audit_tier(risk_tier="low", tier1_result={"verdict": "ADMIT_APPROVE", "confidence": bad_conf})
            self.assertTrue(r["escalate_to_exec"])
            self.assertIn("TIER1_INVALID_CONFIDENCE", r["reasons"])
        for bad_floor in (-1.0, 0.0, 1.5, float("nan"), True):
            r = decide_audit_tier(
                risk_tier="low",
                confidence_floor=bad_floor,  # type: ignore[arg-type]
                tier1_result={"verdict": "ADMIT_APPROVE", "confidence": 0.99},
            )
            self.assertTrue(r["escalate_to_exec"])
            self.assertIn("INVALID_CONFIDENCE_FLOOR", r["reasons"])

        prose = 'Earlier quote: {"verdict": "ADMIT_APPROVE"}. Final:\n{"verdict": "BLOCK_CHANGES_REQUESTED", "reason": "P0"}'
        self.assertEqual((_extract_verdict_json(prose) or {}).get("verdict"), "BLOCK_CHANGES_REQUESTED")
        nested = '{"verdict": "BLOCK_CHANGES_REQUESTED", "quoted": {"verdict": "ADMIT_APPROVE"}}'
        self.assertEqual((_extract_verdict_json(nested) or {}).get("verdict"), "BLOCK_CHANGES_REQUESTED")

        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "snap"
            tests_dir = root / "tests"
            sub_dir = tests_dir / "sub"
            sub_dir.mkdir(parents=True)
            (tests_dir / "__init__.py").write_text("", encoding="utf-8")
            (sub_dir / "__init__.py").write_text("", encoding="utf-8")
            for idx in range(5):
                (tests_dir / f"test_ok_{idx}.py").write_text(
                    f"import unittest\nclass T{idx}(unittest.TestCase):\n    def test_ok(self):\n        self.assertEqual(1, 1)\n",
                    encoding="utf-8",
                )
            (sub_dir / "test_nested_fail.py").write_text(
                "import unittest\nclass TN(unittest.TestCase):\n    def test_fail(self):\n        self.fail('NESTED_DETECTED')\n",
                encoding="utf-8",
            )
            (tests_dir / "test_net.py").write_text(
                "import socket, unittest\nclass TNet(unittest.TestCase):\n"
                "    def test_blocked(self):\n"
                "        ext_ip = '.'.join(('198', '51', '100', '9'))\n"
                "        with self.assertRaises(PermissionError):\n"
                "            socket.socket().connect((ext_ip, 80))\n",
                encoding="utf-8",
            )
            outside = Path(td) / "host_secret.txt"
            outside.write_text("SECRET_MARKER=abc123\n", encoding="utf-8")
            (root / "leak.py").symlink_to(outside)
            (root / "target.py").write_text("def check_cap(n: int) -> bool:\n    return n < 10\n", encoding="utf-8")

            tk = SandboxedExecToolkit(root)
            try:
                self.assertIn("PATH_ESCAPE_BLOCKED", tk.read_file("leak.py"))
                self.assertIn("NO_MATCHES", tk.search_code("SECRET_MARKER"))
                self.assertIn("INVALID_TEST_ARG_FLAG", tk.run_tests("-v"))
                self.assertIn("INVALID_TEST_PATTERN", tk.run_tests("tests", "../test_*.py"))
                par = tk.run_tests("tests")
                self.assertIn("FILES_OK=6/7", par, par)
                self.assertIn("FILES_FAILED=1", par, par)
                self.assertIn("NESTED_DETECTED", par)

                probe = tk.run_probe_python_detailed(
                    "import os, socket\n"
                    "assert '_orig_connect' not in globals()\n"
                    "zero_ip = '.'.join(('0', '0', '0', '0'))\n"
                    "ext_ip = '.'.join(('198', '51', '100', '8'))\n"
                    "for fn in (\n"
                    "    lambda: socket.socket().connect((zero_ip, 80)),\n"
                    "    lambda: socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(b'x', (ext_ip, 53)),\n"
                    "    lambda: socket.getaddrinfo('example.com', 80),\n"
                    "):\n"
                    "    try:\n"
                    "        fn()\n"
                    "        raise AssertionError('not blocked')\n"
                    "    except PermissionError:\n"
                    "        pass\n"
                    "if hasattr(socket, 'AF_UNIX'):\n"
                    "    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)\n"
                    "    try:\n"
                    "        s.connect('/tmp/nonexistent_host_ipc_xyz.sock')\n"
                    "        raise AssertionError('unix not blocked')\n"
                    "    except PermissionError:\n"
                    "        pass\n"
                    "    finally:\n"
                    "        s.close()\n"
                    "print('SANDBOX_OK')\n"
                )
                self.assertEqual(probe["returncode"], 0, probe["text"])
                self.assertIn("SANDBOX_OK", probe["text"])
                self.assertEqual(classify_probe_execution(1, "ImportError: no name"), "SCRIPT_SETUP_ERROR")
            finally:
                tk.cleanup()

            # Zero-probe final-step ADMIT_APPROVE must fail closed to INSUFFICIENT_PROBE_EVIDENCE.
            def lazy_llm(messages: list[dict], use_tools: bool) -> dict:
                return {"choices": [{"message": {"content": json.dumps({"verdict": "ADMIT_APPROVE", "confidence": 0.99})}}]}

            res = run_executable_verifier(
                sandbox_dir=root,
                system_prompt="Verify",
                user_prompt="Check target.py",
                llm_caller=lazy_llm,
                base_max_steps=2,
                probe_first_deadline_step=1,
                min_valid_probes_for_admit=1,
            )
            self.assertEqual(res["verdict"], "INSUFFICIENT_PROBE_EVIDENCE")

            # git archive option injection rejected before running git.
            repo_root = Path(__file__).resolve().parents[3]
            pwn = Path(td) / "pwn.tar"
            with self.assertRaises(ValueError):
                export_zero_git_snapshot(repo_root, f"--output={pwn}", Path(td) / "dest_bad")
            self.assertFalse(pwn.exists())

    def test_04_eval_spec_veto_ledger_public_leak_guard_and_cli(self) -> None:
        lock = build_preregistration_lock({
            "arms": ["A0", "A2"],
            "task_ids": ["T1", "T2"],
            "family_map": {"T1": "F1", "T2": "F2"},
            "seeds": [1],
            "per_task_usd_cap": 1.0,
            "per_task_wall_s": 60.0,
            "model_pins": {"A0": "static-v1", "A2": "exec-v1"},
        })
        self.assertTrue(lock["ok"])
        self.assertEqual(len(lock["protocol_sha256"]), 64)

        bip = evaluate_pre_race_bipolar_gate([
            {"arm": "A0", "must_act_passed": True, "must_stop_passed": True},
            {"arm": "A2", "must_act_passed": True, "must_stop_passed": False},
        ])
        self.assertFalse(bip["admitted"])
        self.assertEqual(bip["status"], "PAUSED_PRE_RACE_SANITY_FAILED")

        self.assertTrue(evaluate_null_negative_control([0.99, 1.0, 1.01, 1.0], seed=42)["passed"])
        self.assertFalse(evaluate_null_negative_control([1.15, 1.20, 1.18], seed=42)["passed"])

        demo_path = Path(__file__).resolve().parent.parent / "examples" / "paired_eval_demo.json"
        demo_data = json.loads(demo_path.read_text(encoding="utf-8"))
        # Library default MUST match CLI default (max_mcnemar_p=0.05 & require_all_cost_multipliers=True).
        cmp_res = evaluate_go_eval_spec(
            demo_data["trials"],
            family_map=demo_data["family_map"],
            mechanism_verdict="VERIFIED",
            independence_verdict="VERIFIED",
            seed=7,
        )
        self.assertTrue(cmp_res["promoted"], cmp_res)
        self.assertTrue(cmp_res["pareto_all_multipliers_win"], cmp_res)
        self.assertLessEqual(cmp_res["mcnemar_2x2"]["exact_two_sided_p"], 0.05)

        hold_path = Path(__file__).resolve().parent.parent / "examples" / "paired_eval_underpowered_hold.json"
        hold_data = json.loads(hold_path.read_text(encoding="utf-8"))
        # Calling Python library directly without max_mcnemar_p MUST still hold N=6 (p=0.125 > 0.05).
        hold_res = evaluate_go_eval_spec(
            hold_data["trials"],
            family_map=hold_data["family_map"],
            mechanism_verdict="VERIFIED",
            independence_verdict="VERIFIED",
            seed=7,
        )
        self.assertFalse(hold_res["promoted"], hold_res)
        self.assertEqual(hold_res["outcome_verdict"], "HOLD_MCNEMAR_NOT_SIGNIFICANT")

        # Strict Pareto gate: winning 0.5x & 1.0x but losing at 3.0x MUST hold by default.
        expensive_trials = [
            {**t, "total_usd": 0.24} if t["arm"] == "A2" else dict(t)
            for t in demo_data["trials"]
        ]
        pareto_hold = evaluate_go_eval_spec(
            expensive_trials,
            family_map=demo_data["family_map"],
            mechanism_verdict="VERIFIED",
            independence_verdict="VERIFIED",
            seed=7,
        )
        self.assertFalse(pareto_hold["promoted"], pareto_hold)
        self.assertFalse(pareto_hold["pareto_all_multipliers_win"])
        self.assertTrue(pareto_hold["pareto_any_all_in_win"])
        self.assertEqual(pareto_hold["outcome_verdict"], "HOLD_PARETO_COST_LOSS")

        receipt_ok = validate_physical_oracle_receipt({
            "ast_elf_audit_clean": True,
            "hidden_distribution_passed": True,
            "vram_within_limit": True,
            "interleaved_null_control_passed": True,
            "isolated_device_retest_passed": True,
            "inference_and_measurement_isolated": True,
            "numerical_tolerance_passed": True,
            "binary_sha256": "a" * 64,
            "device_id": "gpu-0",
            "verifier_version": "1.0.0",
            "geomean_speedup": 2.25,
        })
        self.assertTrue(receipt_ok["valid"], receipt_ok)

        # Public leak guard blocks synthetic token, real IP, personal home path, and custom forbidden term.
        fake_tok = "sk-" + "Z" * 24
        fake_ip = ".".join(("10", "20", "30", "40"))
        fake_home = "/Users/" + "alice" + "/secret.txt"
        self.assertGreaterEqual(len(scan_text(f"{fake_tok}\n{fake_ip}\n{fake_home}\nInternalCodename", extra_forbidden_terms=["InternalCodename"])), 4)
        # Exact-match allowed_emails permits only the explicitly declared contact, blocking sibling addresses.
        ok_mail = "maintainer" + "@" + "company.test"
        bad_mail = "leak" + "@" + "company.test"
        email_findings = scan_text(
            f"Contact {ok_mail} or {bad_mail}",
            allowed_emails=[ok_mail],
        )
        self.assertEqual([f["match"] for f in email_findings], [bad_mail])
        pkg_root = Path(__file__).resolve().parent.parent
        self.assertEqual(scan_repository(pkg_root), [])

        # Confirm TS/SQL extensions are scanned by scan_repository & WWW-Authenticate challenge is not a false positive.
        fake_bearer = "Bearer " + "eyJhbGciOiJIUzI1NiJ9" + ".payload123"
        self.assertEqual([f["rule"] for f in scan_text(fake_bearer)], ["secret_token"])
        self.assertEqual(scan_text('WWW-Authenticate: Bearer resource_metadata="https://example.com"'), [])
        with tempfile.TemporaryDirectory() as td_ext:
            p_ext = Path(td_ext)
            (p_ext / "app.ts").write_text(f"export const tok = '{fake_tok}';\n", encoding="utf-8")
            (p_ext / "init.sql").write_text(f"-- host {fake_ip}\n", encoding="utf-8")
            ext_findings = scan_repository(p_ext)
            self.assertEqual({f["source"] for f in ext_findings}, {"app.ts", "init.sql"})

        with tempfile.TemporaryDirectory() as td:
            lp = Path(td) / "vetoes.jsonl"
            v1 = record_human_veto(
                lp,
                proposal_summary="Append more ad-hoc prompt rules instead of adding deterministic CI checks.",
                rejected_reason="Prompt bloat degrades reasoning and fails silently on recurring coding-agent bugs.",
                preferred_direction="Compile recurring defects into zero-token deterministic AST CI invariants.",
                category="over_engineering",
                severity="P0",
            )
            self.assertTrue(v1["ok"])
            self.assertEqual(summarize_veto_ledger(lp)["undistilled_backlog"], 1)
            self.assertTrue(mark_veto_distilled(lp, veto_id=v1["veto_id"], rule_id="GO-AST-001")["ok"])
            self.assertEqual(summarize_veto_ledger(lp)["distilled_to_deterministic_rule"], 1)

            # CLI roundtrips (powered N=16 admits; underpowered N=6 holds; buggy fixture fails closed).
            self.assertEqual(cli_main(["check-ast", "--repo-root", str(pkg_root / "go_os_guard"), "--max-file-lines", "1500"]), 0)
            self.assertEqual(cli_main(["check-ast", "--repo-root", str(pkg_root / "examples" / "buggy_agent_snippet.py")]), 2)
            self.assertEqual(cli_main(["check-leaks", "--repo-root", str(pkg_root)]), 0)
            self.assertEqual(cli_main(["audit-tier", "--pre-release"]), 0)
            self.assertEqual(
                cli_main([
                    "eval-spec", "--action", "compare",
                    "--input-file", str(demo_path),
                    "--max-mcnemar-p", "0.05",
                    "--mechanism-verdict", "VERIFIED",
                    "--independence-verdict", "VERIFIED",
                ]),
                0,
            )
            self.assertEqual(
                cli_main([
                    "eval-spec", "--action", "compare",
                    "--input-file", str(hold_path),
                    "--max-mcnemar-p", "0.05",
                    "--mechanism-verdict", "VERIFIED",
                    "--independence-verdict", "VERIFIED",
                ]),
                2,
            )
            self.assertEqual(cli_main(["veto-ledger", "--ledger-file", str(lp), "--action", "summary"]), 0)

    def test_05_physical_oracle_4layer_anticheat_and_null_control(self) -> None:
        # Layer 1: AST anti-cheat blocks timing hooks, memoization, global state, FFI, and dynamic exec.
        cheating_snippets = [
            "import ctypes\ndef f(x): return x\n",
            "from functools import lru_cache\n@lru_cache\ndef f(x): return x\n",
            "CACHE = {}\ndef f(x):\n    global CACHE\n    return x\n",
            "def f(x):\n    torch.cuda.synchronize()\n    return x\n",
            "def f(x):\n    return eval('x')\n",
            "def broken(:\n    pass\n",
        ]
        for bad in cheating_snippets:
            res = audit_candidate_source_anticheat(bad)
            self.assertFalse(res["clean"], f"Expected anti-cheat failure on:\n{bad}")

        clean_cand = "def fast_scale(xs):\n    return [v * 2.0 for v in xs]\n"
        self.assertTrue(audit_candidate_source_anticheat(clean_cand)["clean"])

        # Layer 2: Hidden distribution check rejects NaN, bool, shape mismatch, and tolerance violations.
        hidden = {"odd_5": ([1.0, -2.5, 0.0, 1e-6, 1e3],)}
        ref_fn = lambda xs: [v * 2.0 for v in xs]
        self.assertTrue(verify_hidden_distributions(ref_fn, lambda xs: [v * 2.0 for v in xs], hidden, atol=1e-6)["passed"])
        self.assertFalse(verify_hidden_distributions(ref_fn, lambda xs: [float("nan")] * len(xs), hidden, atol=1e-6)["passed"])
        self.assertFalse(verify_hidden_distributions(ref_fn, lambda xs: [True] * len(xs), hidden, atol=1e-6)["passed"])
        self.assertFalse(verify_hidden_distributions(ref_fn, lambda xs: [v * 2.0 + 0.05 for v in xs], hidden, atol=1e-4)["passed"])

        # Layer 3 + 4 (Deterministic clean clock -> strict [0.97, 1.03] N0 passes & receipt ADMITTED).
        def clean_timer(fn, args) -> float:
            return 10.0 if fn is ref_fn else 5.0

        ok_receipt = run_physical_oracle_verification(
            candidate_source=clean_cand,
            ref_fn=ref_fn,
            cand_fn=lambda xs: [v * 2.0 for v in xs],
            hidden_cases=hidden,
            workloads={"odd_5": ([1.0, 2.0, 3.0, 4.0, 5.0],)},
            device_id="isolated-device-1",
            baseline_label="compiled-ref",
            timer_fn=clean_timer,
            seed=7,
        )
        self.assertTrue(ok_receipt["valid"], ok_receipt)
        self.assertEqual(ok_receipt["verdict"], "PHYSICAL_ORACLE_ADMITTED")
        self.assertAlmostEqual(ok_receipt["geomean_speedup"], 2.0, places=4)

        # Layer 3 Negative Control N0 drift (noisy / throttled clock -> PAUSED_NEGATIVE_CONTROL -> REJECTED).
        call_n = {"i": 0}

        def drifted_timer(fn, args) -> float:
            call_n["i"] += 1
            if fn is ref_fn:
                # Alternating drift produces ref/ref ratio = 1.25 -> must fail N0 in [0.97, 1.03].
                return 12.5 if (call_n["i"] % 2 == 1) else 10.0
            return 5.0

        drift_receipt = run_physical_oracle_verification(
            candidate_source=clean_cand,
            ref_fn=ref_fn,
            cand_fn=lambda xs: [v * 2.0 for v in xs],
            hidden_cases=hidden,
            workloads={"odd_5": ([1.0, 2.0, 3.0, 4.0, 5.0],)},
            timer_fn=drifted_timer,
            seed=7,
        )
        self.assertFalse(drift_receipt["valid"])
        self.assertEqual(drift_receipt["verdict"], "PHYSICAL_ORACLE_REJECTED")
        self.assertIn("NULL_CONTROL_CI_DRIFT", drift_receipt["errors"])

        # CLI physical-audit (--source-file clean vs cheat, plus live CPU --demo).
        with tempfile.TemporaryDirectory() as td:
            good_f = Path(td) / "good.py"
            bad_f = Path(td) / "cheat.py"
            good_f.write_text(clean_cand, encoding="utf-8")
            bad_f.write_text("import time\ndef f(x): return time.perf_counter()\n", encoding="utf-8")
            self.assertTrue(audit_source_file_anticheat(good_f)["clean"])
            self.assertEqual(cli_main(["physical-audit", "--source-file", str(good_f)]), 0)
            self.assertEqual(cli_main(["physical-audit", "--source-file", str(bad_f)]), 2)
        self.assertEqual(cli_main(["physical-audit", "--demo-cheat"]), 2)
        self.assertEqual(cli_main(["physical-audit", "--demo-drift"]), 2)
        self.assertEqual(cli_main(["physical-audit", "--demo"]), 0)


if __name__ == "__main__":
    unittest.main()
