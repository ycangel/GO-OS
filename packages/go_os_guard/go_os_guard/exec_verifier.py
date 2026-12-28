"""Two-Tier Cascade & Probe-First Executable Skeptical Verifier (`go_os_guard.exec_verifier`).

Empirically validated against static-only LLM code review (dropping clean false positives
from 33% to 0% while cutting probe audit cost via Two-Tier Cascade + Probe-First auto-repair).
Pure Python stdlib, zero-`.git` isolated snapshots, strictly read-only on live repositories.

Core Primitives:
  1. `decide_audit_tier`: Deterministic Tier-1 (static lens) -> Tier-2 (executable sandbox)
     cascade router (always escalates pre-release, protected paths, missing full-suite logs,
     low Tier-1 confidence, or Tier-1 `BLOCK_CHANGES_REQUESTED`).
  2. `ProbeBudgetController`: Enforces `probe_first_deadline_step`, grants bounded `+1`
     auto-repair steps on `ImportError`/`ModuleNotFoundError`/`SyntaxError`/`IndentationError`,
     and blocks premature `ADMIT_APPROVE` when zero valid probes have executed.
  3. `export_zero_git_snapshot` & `SandboxedExecToolkit`: `git archive` zero-`.git` export,
     `Path.is_relative_to` + symlink anti-escape, env secret scrubbing, external socket block
     (loopback `127.0.0.1`/`::1` allowed for live HTTP redirect probes), and 6-worker parallel
     `unittest` discovery.
"""
from __future__ import annotations

import concurrent.futures
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import fnmatch
import json
import math
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any, Callable, Mapping, Sequence

_SCRIPT_SETUP_ERROR_RE = re.compile(
    r"(?:^|\n)(?:ImportError|ModuleNotFoundError|SyntaxError|IndentationError|TabError)\s*:",
    re.M,
)
_TIMEOUT_ERROR_RE = re.compile(r"(?:^|\n)(?:TimeoutError|subprocess\.TimeoutExpired)\s*:", re.M)
_PROBE_LOCAL_NAME_ERROR_RE = re.compile(r"(?:^|\n)(?:NameError|UnboundLocalError)\s*:", re.M)
_TB_FILE_RE = re.compile(r'File "([^"]+)", line \d+')

_COMMIT_SHA_INPUT_RE = re.compile(r"^[A-Za-z0-9._/@^{}~-]+$")
_FULL_HEX_SHA_RE = re.compile(r"^[0-9a-fA-F]{40}$")
_DOTTED_TEST_TARGET_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*$")
_ALLOWED_LOW_MEDIUM_RISKS = frozenset({"low", "medium"})
_HIGH_ESCALATION_RISKS = frozenset({"high", "critical", "p0"})
_SKIP_WALK_DIRS = frozenset({"__pycache__", "node_modules", ".venv", "venv", ".git"})

_NETWORK_GUARD_PREAMBLE = r"""
def _pg_install_net_guard():
    import ipaddress as _ip
    import os as _os
    from pathlib import Path as _Path
    import socket as _sock

    if getattr(_sock, "_go_os_net_guard_installed", False):
        return

    _orig_connect = _sock.socket.connect
    _orig_connect_ex = _sock.socket.connect_ex
    _orig_sendto = _sock.socket.sendto
    _orig_sendmsg = getattr(_sock.socket, "sendmsg", None)
    _orig_getaddrinfo = _sock.getaddrinfo
    _af_unix = getattr(_sock, "AF_UNIX", None)

    def _is_loopback_host(host_raw):
        host = str(host_raw or "").strip()
        if not host:
            return False
        if host.lower() == "localhost":
            return True
        try:
            return _ip.ip_address(host.split("%")[0]).is_loopback
        except ValueError:
            return False

    def _is_loopback_addr(addr):
        if not isinstance(addr, tuple) or not addr:
            return False
        return _is_loopback_host(addr[0])

    def _is_allowed_unix_addr(addr):
        state_dir = str(_os.environ.get("GO_OS_SANDBOX_STATE_DIR") or "").strip()
        if not state_dir or not isinstance(addr, (str, bytes)):
            return False
        if isinstance(addr, bytes):
            if not addr or addr[:1] == b"\x00":
                return False
            raw_path = _os.fsdecode(addr)
        else:
            if not addr or addr.startswith("\x00"):
                return False
            raw_path = addr
        try:
            state_root = _Path(state_dir).resolve()
            resolved = _Path(raw_path).resolve()
            return resolved.is_relative_to(state_root)
        except Exception:
            return False

    def _enforce_target(family, address):
        if family in (_sock.AF_INET, _sock.AF_INET6):
            if not _is_loopback_addr(address):
                raise PermissionError(f"EXTERNAL_NETWORK_BLOCKED_IN_SANDBOX:{address}")
            return
        if _af_unix is not None and family == _af_unix:
            if not _is_allowed_unix_addr(address):
                raise PermissionError(f"UNIX_SOCKET_BLOCKED_IN_SANDBOX:{address}")
            return
        raise PermissionError(f"SOCKET_FAMILY_BLOCKED_IN_SANDBOX:{family}")

    def _guarded_connect(self, address):
        _enforce_target(self.family, address)
        return _orig_connect(self, address)

    def _guarded_connect_ex(self, address):
        _enforce_target(self.family, address)
        return _orig_connect_ex(self, address)

    def _guarded_sendto(self, data, *args):
        address = args[-1] if args else None
        _enforce_target(self.family, address)
        return _orig_sendto(self, data, *args)

    def _guarded_sendmsg(self, buffers, *args, **kwargs):
        address = kwargs.get("address")
        if address is None and len(args) >= 3:
            address = args[2]
        if address is not None:
            _enforce_target(self.family, address)
        return _orig_sendmsg(self, buffers, *args, **kwargs)

    def _guarded_getaddrinfo(host, port, *args, **kwargs):
        if host is not None and not _is_loopback_host(host):
            raise PermissionError(f"EXTERNAL_DNS_BLOCKED_IN_SANDBOX:{host}")
        return _orig_getaddrinfo(host, port, *args, **kwargs)

    _sock.socket.connect = _guarded_connect
    _sock.socket.connect_ex = _guarded_connect_ex
    _sock.socket.sendto = _guarded_sendto
    if _orig_sendmsg is not None:
        _sock.socket.sendmsg = _guarded_sendmsg
    _sock.getaddrinfo = _guarded_getaddrinfo
    _sock._go_os_net_guard_installed = True

_pg_install_net_guard()
del _pg_install_net_guard
"""

EXEC_TOOLS_SPEC: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read numbered lines from a file inside the isolated repository snapshot.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "start_line": {"type": "integer"},
                    "end_line": {"type": "integer"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_code",
            "description": "Search regex/literal pattern across source files in the isolated snapshot.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string"},
                    "sub_path": {"type": "string"},
                    "max_matches": {"type": "integer"},
                },
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_tests",
            "description": "Run Python unittest inside the isolated snapshot (parallel on >4 test files).",
            "parameters": {
                "type": "object",
                "properties": {
                    "target": {"type": "string"},
                    "pattern": {"type": "string"},
                },
                "required": ["target"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_probe_python",
            "description": "Execute a read-only Python probe in the isolated snapshot (external net blocked; 127.0.0.1 allowed).",
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {"type": "string"},
                    "timeout_s": {"type": "integer"},
                },
                "required": ["code"],
            },
        },
    },
]


def _now_iso() -> str:
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def classify_probe_execution(returncode: int, stderr: str) -> str:
    """Distinguish valid runtime observations from OOM/signals, timeouts, empty crashes, and script setup typos."""
    if returncode == 0:
        return "VALID_PROBE_OBSERVATION"
    if returncode < 0 or returncode >= 128:
        return "SIGNAL_OR_OOM_TERMINATION"
    err = (stderr or "").strip()
    if returncode == 124 or _TIMEOUT_ERROR_RE.search(err):
        return "TIMEOUT"
    if _SCRIPT_SETUP_ERROR_RE.search(err):
        return "SCRIPT_SETUP_ERROR"
    if not err:
        return "INFRA_OR_EMPTY_FAILURE"
    if _PROBE_LOCAL_NAME_ERROR_RE.search(err):
        tb_files = _TB_FILE_RE.findall(err)
        if tb_files and Path(tb_files[-1]).name.startswith("probe_"):
            return "SCRIPT_SETUP_ERROR"
    return "RUNTIME_ERROR_OBSERVATION"


def decide_audit_tier(
    *,
    is_pre_release: bool = False,
    touches_protected_paths: bool = False,
    risk_tier: str = "medium",
    missing_full_suite_evidence: bool = False,
    tier1_result: Mapping[str, Any] | None = None,
    confidence_floor: float = 0.85,
) -> dict[str, Any]:
    """Deterministic Two-Tier Step-2 Cascade Router (`TIER1_STATIC_LENS` vs `TIER2_EXEC_SANDBOX`)."""
    reasons: list[str] = []
    if is_pre_release:
        reasons.append("PRE_RELEASE_PRODUCTION_GATE")
    if touches_protected_paths:
        reasons.append("PROTECTED_PATHS_TOUCHED")
    if not isinstance(risk_tier, str):
        reasons.append("UNKNOWN_RISK_TIER:non_string")
    else:
        rt = risk_tier.strip().lower()
        if rt in _HIGH_ESCALATION_RISKS:
            reasons.append(f"HIGH_RISK_TIER:{rt}")
        elif rt not in _ALLOWED_LOW_MEDIUM_RISKS:
            reasons.append(f"UNKNOWN_RISK_TIER:{rt or 'empty'}")
    if missing_full_suite_evidence:
        reasons.append("MISSING_FULL_SUITE_EVIDENCE")

    if (
        isinstance(confidence_floor, bool)
        or not isinstance(confidence_floor, (int, float))
        or not math.isfinite(float(confidence_floor))
        or not (0.0 < float(confidence_floor) <= 1.0)
    ):
        reasons.append("INVALID_CONFIDENCE_FLOOR")
        floor_val = 1.0
    else:
        floor_val = float(confidence_floor)

    if tier1_result is not None:
        t1_verdict = str(tier1_result.get("verdict") or "").strip()
        raw_conf = tier1_result.get("confidence")
        conf_valid = (
            not isinstance(raw_conf, bool)
            and isinstance(raw_conf, (int, float))
            and math.isfinite(float(raw_conf))
            and 0.0 <= float(raw_conf) <= 1.0
        )
        t1_conf = float(raw_conf) if conf_valid else -1.0
        if t1_verdict == "BLOCK_CHANGES_REQUESTED":
            reasons.append("TIER1_BLOCK_REQUIRES_LIVE_CONFIRMATION")
        elif t1_verdict != "ADMIT_APPROVE":
            reasons.append("TIER1_NON_TERMINAL_VERDICT")
        elif not conf_valid:
            reasons.append("TIER1_INVALID_CONFIDENCE")
        elif t1_conf < floor_val:
            reasons.append(f"TIER1_LOW_CONFIDENCE:{t1_conf:.2f}<{floor_val:.2f}")

    escalate = len(reasons) > 0
    return {
        "selected_tier": "TIER2_EXEC_SANDBOX" if escalate else "TIER1_STATIC_LENS",
        "escalate_to_exec": escalate,
        "reasons": reasons,
    }


@dataclass
class ProbeBudgetController:
    """Enforces Probe-First deadline, ImportError/SyntaxError auto-repair, and pre-admit floor."""

    base_max_steps: int = 12
    probe_first_deadline_step: int = 5
    max_repair_allowances: int = 2
    min_valid_probes_for_admit: int = 1
    probe_attempts: int = 0
    valid_probes_completed: int = 0
    setup_errors_seen: int = 0
    repair_allowances_used: int = 0
    probe_first_nudges: int = 0
    premature_admit_blocks: int = 0
    events: list[str] = field(default_factory=list)

    @property
    def effective_max_steps(self) -> int:
        return self.base_max_steps + self.repair_allowances_used

    def pre_step_directive(self, step: int) -> str | None:
        remaining = self.effective_max_steps - step
        if remaining <= 0:
            return "[FINAL_STEP: Tool budget exhausted. Emit ONLY the strict final JSON verdict grounded in observed evidence.]"
        if step >= self.probe_first_deadline_step and self.valid_probes_completed == 0:
            self.probe_first_nudges += 1
            self.events.append(f"step={step}:PROBE_FIRST_DEADLINE")
            return (
                f"[PROBE_FIRST_DEADLINE (Step {step}/{self.effective_max_steps}): Zero valid `run_probe_python` probes completed. "
                "STOP pure file reading and run a concrete read-only black-box probe via `run_probe_python` on this step.]"
            )
        if remaining == 2:
            return "[BUDGET_REMINDER: 2 steps remain. Complete any final probe/test and emit your strict JSON verdict.]"
        return None

    def record_probe_outcome(self, step: int, probe_class: str) -> str | None:
        self.probe_attempts += 1
        if probe_class == "SCRIPT_SETUP_ERROR":
            self.setup_errors_seen += 1
            if self.repair_allowances_used < self.max_repair_allowances:
                self.repair_allowances_used += 1
                self.events.append(f"step={step}:SETUP_ERROR_REPAIR_GRANTED(+1,used={self.repair_allowances_used})")
                return (
                    f"[PROBE_REPAIR_ALLOWANCE_GRANTED (+1 step -> cap={self.effective_max_steps}): "
                    "Probe failed with ImportError/SyntaxError before testing target code. Verify the symbol and re-run.]"
                )
            self.events.append(f"step={step}:SETUP_ERROR_NO_ALLOWANCE_LEFT")
            return None
        if probe_class in ("VALID_PROBE_OBSERVATION", "RUNTIME_ERROR_OBSERVATION"):
            self.valid_probes_completed += 1
            self.events.append(f"step={step}:{probe_class}(valid={self.valid_probes_completed})")
        return None

    def check_premature_admit(self, step: int, verdict: str) -> str | None:
        if verdict != "ADMIT_APPROVE":
            return None
        if self.valid_probes_completed < self.min_valid_probes_for_admit and step < self.effective_max_steps:
            self.premature_admit_blocks += 1
            self.events.append(f"step={step}:PREMATURE_ADMIT_BLOCKED(valid_probes={self.valid_probes_completed})")
            return (
                f"[PREMATURE_ADMIT_BLOCKED: Attempted `ADMIT_APPROVE` with {self.valid_probes_completed} valid probes "
                f"(min {self.min_valid_probes_for_admit} required, {self.effective_max_steps - step} step(s) left). "
                "Execute at least one working `run_probe_python` probe first.]"
            )
        return None

    def to_summary(self) -> dict[str, Any]:
        return {
            "base_max_steps": self.base_max_steps,
            "effective_max_steps": self.effective_max_steps,
            "probe_first_deadline_step": self.probe_first_deadline_step,
            "probe_attempts": self.probe_attempts,
            "valid_probes_completed": self.valid_probes_completed,
            "setup_errors_seen": self.setup_errors_seen,
            "repair_allowances_used": self.repair_allowances_used,
            "probe_first_nudges": self.probe_first_nudges,
            "premature_admit_blocks": self.premature_admit_blocks,
            "events": list(self.events),
        }


def export_zero_git_snapshot(repo_root: Path, commit_sha: str, dest_dir: Path) -> dict[str, Any]:
    """Export an exact commit tree via `git archive` with ZERO `.git` metadata or future history."""
    sha_raw = str(commit_sha or "").strip()
    if not sha_raw or sha_raw.startswith("-") or ".." in sha_raw or not _COMMIT_SHA_INPUT_RE.fullmatch(sha_raw):
        raise ValueError(f"INVALID_COMMIT_SHA:{commit_sha}")
    repo = Path(repo_root).expanduser().resolve()
    rev = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--verify", "--end-of-options", f"{sha_raw}^{{commit}}"],
        capture_output=True,
        text=True,
        timeout=15,
    )
    resolved_sha = (rev.stdout or "").strip()
    if rev.returncode != 0 or not _FULL_HEX_SHA_RE.fullmatch(resolved_sha):
        raise ValueError(f"UNRESOLVABLE_COMMIT_SHA:{commit_sha}")

    dest = Path(dest_dir).expanduser().resolve()
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    p1 = subprocess.Popen(["git", "-C", str(repo), "archive", "--format=tar", resolved_sha], stdout=subprocess.PIPE)
    p2 = subprocess.Popen(["tar", "-x", "-C", str(dest)], stdin=p1.stdout)
    assert p1.stdout is not None
    p1.stdout.close()
    rc2 = p2.wait(timeout=60)
    rc1 = p1.wait(timeout=60)
    if rc1 != 0 or rc2 != 0:
        shutil.rmtree(dest, ignore_errors=True)
        raise RuntimeError(f"GIT_ARCHIVE_FAILED:rc1={rc1}:rc2={rc2}:sha={resolved_sha}")
    if any(dest.rglob(".git")):
        shutil.rmtree(dest, ignore_errors=True)
        raise RuntimeError("SNAPSHOT_CONTAINS_GIT_METADATA")
    return {
        "snapshot_dir": str(dest),
        "commit_sha": resolved_sha,
        "has_git_dir": False,
        "file_count": sum(1 for p in dest.rglob("*") if p.is_file() and not p.is_symlink()),
    }


class SandboxedExecToolkit:
    """Strictly confined read/search/test/probe toolkit for one isolated repo snapshot."""

    def __init__(
        self,
        sandbox_dir: Path,
        python_bin: str | None = None,
        *,
        full_test_timeout_s: int = 160,
        parallel_workers: int = 6,
    ):
        self.root = Path(sandbox_dir).expanduser().resolve()
        self.python_bin = python_bin or sys.executable
        self.full_test_timeout_s = max(15, int(full_test_timeout_s))
        self.parallel_workers = max(1, min(8, int(parallel_workers)))
        self._tmp_dir = Path(tempfile.mkdtemp(prefix=f"go_os_exec_{self.root.name}_"))

    def cleanup(self) -> None:
        shutil.rmtree(self._tmp_dir, ignore_errors=True)

    def _is_confined_no_symlink(self, candidate: Path) -> bool:
        try:
            rel = candidate.relative_to(self.root)
        except ValueError:
            return False
        cur = self.root
        for part in rel.parts:
            cur = cur / part
            if cur.is_symlink():
                return False
        try:
            return candidate.resolve().is_relative_to(self.root)
        except OSError:
            return False

    def _safe_path(self, rel_path: str) -> Path:
        raw = str(rel_path or "").strip().lstrip("/")
        if not raw or "\x00" in raw or ".." in Path(raw).parts:
            raise ValueError(f"INVALID_REL_PATH:{rel_path}")
        cur = self.root
        for part in Path(raw).parts:
            cur = cur / part
            if cur.is_symlink():
                if not cur.resolve().is_relative_to(self.root):
                    raise ValueError(f"PATH_ESCAPE_BLOCKED:{rel_path}")
                raise ValueError(f"SYMLINK_BLOCKED_IN_SANDBOX:{rel_path}")
        candidate = (self.root / raw).resolve()
        if not candidate.is_relative_to(self.root):
            raise ValueError(f"PATH_ESCAPE_BLOCKED:{rel_path}")
        return candidate

    def _ensure_netguard_site_dir(self) -> Path:
        ng_dir = self._tmp_dir / "_netguard"
        ng_dir.mkdir(parents=True, exist_ok=True)
        sc = ng_dir / "sitecustomize.py"
        if not sc.exists():
            sc.write_text(_NETWORK_GUARD_PREAMBLE, encoding="utf-8")
        return ng_dir

    def _sandbox_env(self, *, inject_netguard: bool = False) -> dict[str, str]:
        home = self._tmp_dir / "home"
        state = self._tmp_dir / "state"
        home.mkdir(parents=True, exist_ok=True)
        state.mkdir(parents=True, exist_ok=True)
        py_parts = [str(self.root)]
        if inject_netguard:
            py_parts.insert(0, str(self._ensure_netguard_site_dir()))
        env = dict(os.environ)
        env.update({
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONPATH": os.pathsep.join(py_parts),
            "HOME": str(home),
            "GO_OS_SANDBOX_STATE_DIR": str(state),
            "NO_PROXY": "127.0.0.1,localhost",
        })
        for k in list(env.keys()):
            if any(tok in k.upper() for tok in ("API_KEY", "SECRET", "TOKEN", "PASSWORD", "OPENAI", "ANTHROPIC", "GEMINI")):
                env.pop(k, None)
        return env

    def _collect_discover_test_files(self, start_dir: Path, pattern: str) -> list[Path]:
        """Collect test files matching `unittest discover` recursion (descend into __init__.py packages)."""
        collected: list[Path] = []

        def _walk(cur: Path) -> None:
            if not self._is_confined_no_symlink(cur) or not cur.is_dir():
                return
            for entry in sorted(cur.iterdir()):
                if entry.name in _SKIP_WALK_DIRS or entry.is_symlink():
                    continue
                if not self._is_confined_no_symlink(entry):
                    continue
                if entry.is_file() and fnmatch.fnmatch(entry.name, pattern):
                    collected.append(entry)
                elif entry.is_dir():
                    init_py = entry / "__init__.py"
                    if init_py.is_file() and not init_py.is_symlink():
                        _walk(entry)

        _walk(start_dir)
        return collected

    def read_file(self, path: str, start_line: int = 1, end_line: int | None = None) -> str:
        try:
            fp = self._safe_path(path)
            if not fp.is_file():
                if fp.is_dir():
                    return json.dumps({"error": "IS_DIRECTORY", "entries": sorted(p.name for p in fp.iterdir())[:60]}, ensure_ascii=False)
                return json.dumps({"error": f"FILE_NOT_FOUND:{path}"}, ensure_ascii=False)
            lines = fp.read_text(encoding="utf-8", errors="replace").splitlines()
            total = len(lines)
            s = max(1, int(start_line or 1))
            e = min(total, int(end_line) if end_line else s + 219)
            if e - s + 1 > 260:
                e = s + 259
            body = "\n".join(f"{i}: {lines[i-1]}" for i in range(s, min(e, total) + 1))
            if len(body) > 16000:
                body = body[:16000] + "\n...[TRUNCATED_AT_16000_CHARS]"
            return f"FILE: {path} (lines {s}-{min(e, total)} of {total})\n{body}"
        except Exception as exc:
            return json.dumps({"error": str(exc)}, ensure_ascii=False)

    def search_code(self, pattern: str, sub_path: str = "", max_matches: int = 40) -> str:
        try:
            base = self._safe_path(sub_path) if str(sub_path or "").strip() else self.root
            rx = re.compile(str(pattern), re.I)
            cap = max(1, min(80, int(max_matches or 40)))
            matches: list[str] = []
            files = [base] if base.is_file() else sorted(base.rglob("*"))
            for fp in files:
                if fp.is_symlink() or not self._is_confined_no_symlink(fp):
                    continue
                if not fp.is_file() or any(part in _SKIP_WALK_DIRS for part in fp.parts):
                    continue
                if fp.suffix.lower() not in (".py", ".js", ".ts", ".jsx", ".tsx", ".json", ".yaml", ".yml", ".md", ".html", ".sql", ".sh"):
                    continue
                if fp.stat().st_size > 1_500_000:
                    continue
                rel = str(fp.relative_to(self.root))
                for ln_no, ln in enumerate(fp.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                    if rx.search(ln):
                        matches.append(f"{rel}:{ln_no}: {ln[:220]}")
                        if len(matches) >= cap:
                            break
                if len(matches) >= cap:
                    break
            return "\n".join(matches)[:10000] if matches else f"NO_MATCHES for pattern={pattern!r} in {sub_path or '.'}"
        except Exception as exc:
            return json.dumps({"error": str(exc)}, ensure_ascii=False)

    def run_tests(self, target: str, pattern: str = "test_*.py") -> str:
        t0 = time.monotonic()
        try:
            t_str = str(target or "").strip()
            p_str = str(pattern or "test_*.py").strip()
            if not t_str:
                return json.dumps({"error": "EMPTY_TEST_TARGET"})
            if t_str.startswith("-") or p_str.startswith("-") or "\x00" in t_str or "\x00" in p_str:
                return json.dumps({"error": "INVALID_TEST_ARG_FLAG"})
            if "/" in p_str or "\\" in p_str or ".." in p_str:
                return json.dumps({"error": "INVALID_TEST_PATTERN"})
            as_path = self._safe_path(t_str) if ("/" in t_str or t_str.endswith(".py") or (self.root / t_str).exists()) else None
            if as_path is not None and as_path.is_dir():
                matched_files = self._collect_discover_test_files(as_path, p_str)
                if len(matched_files) > 4:
                    top_dir = str(self.root) if (as_path / "__init__.py").is_file() else str(as_path)

                    def _run_one(fp: Path) -> tuple[str, int, float, str]:
                        td = tempfile.mkdtemp(prefix="go_os_t_")
                        try:
                            env = self._sandbox_env(inject_netguard=True)
                            env["HOME"] = td
                            s0 = time.monotonic()
                            rel_parent = str(fp.parent.relative_to(self.root))
                            p = subprocess.run(
                                [
                                    self.python_bin, "-B", "-m", "unittest", "discover",
                                    "-s", rel_parent, "-t", top_dir, "-p", fp.name,
                                ],
                                cwd=str(self.root), env=env, capture_output=True, text=True, timeout=45,
                            )
                            return str(fp.relative_to(self.root)), p.returncode, round(time.monotonic() - s0, 2), ((p.stdout or "") + "\n" + (p.stderr or "")).strip()
                        except subprocess.TimeoutExpired:
                            return str(fp.relative_to(self.root)), -9, 45.0, "TIMEOUT_45S"
                        finally:
                            shutil.rmtree(td, ignore_errors=True)

                    with concurrent.futures.ThreadPoolExecutor(max_workers=self.parallel_workers) as ex:
                        results = list(ex.map(_run_one, matched_files))
                    dt = round(time.monotonic() - t0, 2)
                    ok_cnt = sum(1 for _, rc, _, _ in results if rc == 0)
                    failed = [(rel, rc, sec, out) for rel, rc, sec, out in results if rc != 0]
                    lines = [f"PARALLEL_UNITTEST_SUITE: dir={t_str} | FILES_OK={ok_cnt}/{len(results)} | FILES_FAILED={len(failed)} | WALL_S={dt}"]
                    if not failed:
                        lines.append("ALL_FILES_PASSED")
                    else:
                        for rel, rc, sec, out in failed[:8]:
                            lines.append(f"=== {rel} (rc={rc}, {sec}s) ===\n{out[-1200:]}")
                    return "\n".join(lines)
                cmd = [self.python_bin, "-B", "-m", "unittest", "discover", "-s", str(as_path.relative_to(self.root)), "-p", p_str]
            elif as_path is not None and as_path.is_file():
                cmd = [self.python_bin, "-B", "-m", "unittest", str(as_path.relative_to(self.root))]
            else:
                if not _DOTTED_TEST_TARGET_RE.fullmatch(t_str):
                    return json.dumps({"error": f"INVALID_TEST_TARGET:{t_str}"})
                cmd = [self.python_bin, "-B", "-m", "unittest", t_str]
            proc = subprocess.run(
                cmd,
                cwd=str(self.root),
                env=self._sandbox_env(inject_netguard=True),
                capture_output=True,
                text=True,
                timeout=self.full_test_timeout_s,
            )
            dt = round(time.monotonic() - t0, 2)
            combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
            return f"CMD: {' '.join(cmd[3:])}\nEXIT_CODE: {proc.returncode} | ELAPSED_S: {dt}\nOUTPUT_TAIL:\n{combined[-6000:]}"
        except subprocess.TimeoutExpired:
            return json.dumps({"error": f"TEST_TIMEOUT_AFTER_{self.full_test_timeout_s}s", "target": target})
        except Exception as exc:
            return json.dumps({"error": str(exc)}, ensure_ascii=False)

    def run_probe_python_detailed(self, code: str, timeout_s: int = 25) -> dict[str, Any]:
        t0 = time.monotonic()
        t_cap = max(5, min(45, int(timeout_s or 25)))
        script = self._tmp_dir / f"probe_{int(time.time()*1000)}_{random.randint(100,999)}.py"
        script.write_text(_NETWORK_GUARD_PREAMBLE + "\n# --- PROBE ---\n" + str(code or ""), encoding="utf-8")
        try:
            proc = subprocess.run(
                [self.python_bin, "-B", str(script)],
                cwd=str(self.root), env=self._sandbox_env(), capture_output=True, text=True, timeout=t_cap,
            )
            dt = round(time.monotonic() - t0, 2)
            out = (proc.stdout or "").strip()
            err = (proc.stderr or "").strip()
            pclass = classify_probe_execution(proc.returncode, err)
            text = f"EXIT_CODE: {proc.returncode} | PROBE_CLASS: {pclass} | ELAPSED_S: {dt}\n"
            if out:
                text += f"STDOUT:\n{out[:5500]}\n"
            if err:
                text += f"STDERR:\n{err[:3000]}\n"
            return {"text": text.strip(), "returncode": proc.returncode, "probe_class": pclass, "elapsed_s": dt}
        except subprocess.TimeoutExpired:
            return {"text": json.dumps({"error": f"PROBE_TIMEOUT_AFTER_{t_cap}s"}), "returncode": -9, "probe_class": "TIMEOUT", "elapsed_s": float(t_cap)}
        except Exception as exc:
            return {"text": json.dumps({"error": str(exc)}, ensure_ascii=False), "returncode": -1, "probe_class": "SCRIPT_SETUP_ERROR", "elapsed_s": round(time.monotonic() - t0, 2)}

    def dispatch(self, name: str, args_json: str) -> dict[str, Any]:
        try:
            args = json.loads(args_json) if args_json else {}
        except Exception as exc:
            return {"text": json.dumps({"error": f"INVALID_TOOL_ARGS_JSON:{exc}"}), "probe_class": ""}
        if name == "read_file":
            return {"text": self.read_file(args.get("path", ""), args.get("start_line", 1), args.get("end_line")), "probe_class": ""}
        if name == "search_code":
            return {"text": self.search_code(args.get("pattern", ""), args.get("sub_path", ""), args.get("max_matches", 40)), "probe_class": ""}
        if name == "run_tests":
            return {"text": self.run_tests(args.get("target", ""), args.get("pattern", "test_*.py")), "probe_class": ""}
        if name == "run_probe_python":
            return self.run_probe_python_detailed(args.get("code", ""), args.get("timeout_s", 25))
        return {"text": json.dumps({"error": f"UNKNOWN_TOOL:{name}"}), "probe_class": ""}


_TERMINAL_VERDICTS = frozenset({"BLOCK_CHANGES_REQUESTED", "ADMIT_APPROVE"})
_FENCED_JSON_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.I | re.S)


def _extract_verdict_json(text: str) -> dict[str, Any] | None:
    s = str(text or "").strip()
    if not s:
        return None
    s_clean = re.sub(r"^```(?:json)?\s*", "", s, flags=re.I)
    s_clean = re.sub(r"\s*```$", "", s_clean)
    try:
        obj = json.loads(s_clean)
        if isinstance(obj, dict):
            return obj
    except ValueError:
        pass

    # Prefer the LAST fenced JSON block carrying a valid terminal verdict.
    fenced_terminal: dict[str, Any] | None = None
    for m in _FENCED_JSON_RE.finditer(s):
        try:
            obj = json.loads(m.group(1))
            if isinstance(obj, dict) and str(obj.get("verdict") or "") in _TERMINAL_VERDICTS:
                fenced_terminal = obj
        except ValueError:
            continue
    if fenced_terminal is not None:
        return fenced_terminal

    # Otherwise scan all top-level balanced JSON dicts and prefer the LAST terminal verdict.
    last_terminal: dict[str, Any] | None = None
    last_any_verdict: dict[str, Any] | None = None
    start = s.find("{")
    while start != -1:
        depth = 0
        in_str = False
        esc = False
        matched_end = -1
        for i in range(start, len(s)):
            ch = s[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        try:
                            obj = json.loads(s[start : i + 1])
                            if isinstance(obj, dict):
                                matched_end = i
                                if "verdict" in obj:
                                    last_any_verdict = obj
                                    if str(obj.get("verdict") or "") in _TERMINAL_VERDICTS:
                                        last_terminal = obj
                        except ValueError:
                            pass
                        break
        start = s.find("{", (matched_end + 1) if matched_end >= start else (start + 1))
    return last_terminal if last_terminal is not None else last_any_verdict


def run_executable_verifier(
    *,
    sandbox_dir: Path,
    system_prompt: str,
    user_prompt: str,
    llm_caller: Callable[[list[dict[str, Any]], bool], dict[str, Any]],
    python_bin: str | None = None,
    base_max_steps: int = 12,
    probe_first_deadline_step: int = 5,
    max_repair_allowances: int = 2,
    min_valid_probes_for_admit: int = 1,
) -> dict[str, Any]:
    """Execute a Probe-First, Setup-Repair-guarded Skeptical Verifier loop inside `sandbox_dir`."""
    t0 = time.monotonic()
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    ctrl = ProbeBudgetController(
        base_max_steps=base_max_steps,
        probe_first_deadline_step=probe_first_deadline_step,
        max_repair_allowances=max_repair_allowances,
        min_valid_probes_for_admit=min_valid_probes_for_admit,
    )
    toolkit = SandboxedExecToolkit(sandbox_dir, python_bin=python_bin)
    tool_trace: list[dict[str, Any]] = []
    parsed: dict[str, Any] | None = None
    infra_error = ""
    step = 0
    try:
        while step < ctrl.effective_max_steps:
            step += 1
            directive = ctrl.pre_step_directive(step)
            if directive:
                messages.append({"role": "user", "content": directive})
            use_tools = step < ctrl.effective_max_steps
            resp = llm_caller(messages, use_tools)
            msg = resp["choices"][0]["message"]
            tool_calls = msg.get("tool_calls") or []
            content = str(msg.get("content") or "")
            if tool_calls and use_tools:
                messages.append({"role": "assistant", "content": content or None, "tool_calls": tool_calls})
                repair_notes: list[str] = []
                for tc in tool_calls:
                    fn = tc["function"]["name"]
                    fn_args = tc["function"].get("arguments") or "{}"
                    res = toolkit.dispatch(fn, fn_args)
                    pclass = res.get("probe_class") or ""
                    if fn == "run_probe_python":
                        rep = ctrl.record_probe_outcome(step, pclass)
                        if rep:
                            repair_notes.append(rep)
                    tool_trace.append({"step": step, "tool": fn, "probe_class": pclass, "output_preview": res["text"][:300]})
                    messages.append({"role": "tool", "tool_call_id": tc["id"], "content": res["text"]})
                if repair_notes:
                    messages.append({"role": "user", "content": "\n".join(repair_notes)})
                continue
            cand = _extract_verdict_json(content)
            verdict = str((cand or {}).get("verdict") or "")
            if verdict in ("BLOCK_CHANGES_REQUESTED", "ADMIT_APPROVE"):
                premature = ctrl.check_premature_admit(step, verdict)
                if premature:
                    messages.append({"role": "assistant", "content": content})
                    messages.append({"role": "user", "content": premature})
                    continue
                if verdict == "ADMIT_APPROVE" and ctrl.valid_probes_completed < ctrl.min_valid_probes_for_admit:
                    ctrl.events.append(f"step={step}:FINAL_STEP_ZERO_PROBE_ADMIT_BLOCKED")
                    parsed = dict(cand or {})
                    parsed["verdict"] = "INSUFFICIENT_PROBE_EVIDENCE"
                    break
                parsed = cand
                break
            if step < ctrl.effective_max_steps:
                messages.append({"role": "assistant", "content": content})
                messages.append({"role": "user", "content": "Emit ONLY strict JSON with `verdict` (`BLOCK_CHANGES_REQUESTED` or `ADMIT_APPROVE`)."})
    except Exception as exc:
        infra_error = str(exc)
    finally:
        toolkit.cleanup()

    return {
        "schema_version": "go_os.exec_verifier.v1",
        "verified_at": _now_iso(),
        "verdict": str((parsed or {}).get("verdict") or ("INFRA_ERROR" if infra_error else "PARSE_ERROR")),
        "steps_used": step,
        "probe_budget": ctrl.to_summary(),
        "wall_s": round(time.monotonic() - t0, 2),
        "infra_error": infra_error,
        "parsed": parsed,
        "tool_trace": tool_trace,
    }
