"""Deliberately buggy AI-coding-agent fixture for the 10-second `go-os-guard check-ast` demo.

Run:
    PYTHONPATH=packages/go_os_guard python3 -m go_os_guard check-ast \
      --repo-root packages/go_os_guard/examples/buggy_agent_snippet.py

This single 45-line file contains 9 real failure patterns commonly emitted by coding agents
(GO-AST-001, 002, 003, 005, 006, 007, 008, 009, 010) — all caught deterministically in <50ms.
"""
import json
import subprocess
import unittest.mock as mock

import requests


def sync_records(cmd, items=[]):  # GO-AST-003: mutable default argument
    try:
        subprocess.run(args=cmd, shell=True)  # GO-AST-002 (no timeout) + GO-AST-005 (dynamic shell=True)
    except Exception:  # GO-AST-001: silent error swallow
        pass
    return json.dumps({"items": items, "primary_status": "ok"})[:80]  # GO-AST-010: corrupts JSON


def verify_auth_token(token):
    try:
        return bool(token)
    except RuntimeError:
        return True  # GO-AST-006: security gate fails open


def fetch_remote_secret(url, api_token):
    hdrs = {"Authorization": f"Bearer {api_token}"}
    return requests.get(url, headers=hdrs, timeout=5)  # GO-AST-007: 3xx redirect leaks Authorization header


def check_budget_limit(amount):
    return float(amount) <= 100.0  # GO-AST-009: `True` (1.0) & `NaN` silently pass cap check


def patch_helper():
    return mock.patch("os.path.exists")  # GO-AST-008: missing autospec=True hides signature drift
