"""Read-only, strictly confined Python edge-case self-probe for autonomous coding agents (GO OS Harness Gen-10 / Gen-18).

Defense-in-depth confinement:
  1. Primary production path (`run_docker_edge_probe`): executes inside `DockerBoundarySandbox`
     (`--network=none --read-only --cap-drop=ALL --pids-limit=128` + memory/CPU caps) with
     `read_only_mode=True` and `protected`/`.env`/`.state`/`.git`/`.jj` never mounted.
  2. Offline host-subprocess fallback (`run_sandboxed_edge_probe`, for non-Docker unit tests):
     - Snapshot excludes `protected`, `.env*`, `.state`, `.git`, `.jj`, symlinks, and key files.
     - Static AST pre-check rejects dangerous imports, dynamic eval/exec, and mutating `os.*` attrs.
     - Runtime `sys.addaudithook` freezes `_realpath`/`_sep`/`_fsdecode` in closure locals before
       untrusted code runs, denies ALL write `open` modes (even inside snapshot), denies all
       mutating FS/link/unlink/rename/truncate/chmod/process/signal/network audit events, and
       applies `resource.setrlimit` CPU/fsize/nofile/memory caps.
"""
from __future__ import annotations

import ast
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Mapping, Sequence

from go_os_guard.harness.path_guard import norm_path, patterns_overlap

_BANNED_IMPORT_ROOTS = frozenset(
    {
        "subprocess",
        "socket",
        "ctypes",
        "multiprocessing",
        "urllib",
        "http",
        "requests",
        "httpx",
        "aiohttp",
        "ftplib",
        "smtplib",
        "telnetlib",
        "webbrowser",
        "shutil",
        "glob",
        "pty",
        "fcntl",
        "resource",
        "signal",
        "posixpath",
        "ntpath",
        "genericpath",
    }
)

_BANNED_OS_ATTRS = frozenset(
    {
        "system",
        "popen",
        "walk",
        "listdir",
        "scandir",
        "fork",
        "forkpty",
        "execv",
        "execve",
        "execl",
        "execlp",
        "execvp",
        "execvpe",
        "spawnv",
        "spawnve",
        "posix_spawn",
        "posix_spawnp",
        "kill",
        "killpg",
        "unlink",
        "remove",
        "rmdir",
        "removedirs",
        "rename",
        "renames",
        "replace",
        "link",
        "symlink",
        "truncate",
        "chmod",
        "chown",
        "lchown",
        "mkdir",
        "makedirs",
        "mkfifo",
        "mknod",
    }
)

_EXTRA_SENSITIVE_PROTECTED: tuple[str, ...] = (
    ".env",
    ".env.*",
    "**/.env",
    "**/.env.*",
    ".state",
    ".state/**",
    "**/.state/**",
    "*.pem",
    "*.key",
)

_IGNORE_DIRS = {".git", ".jj", ".state", "__pycache__", ".venv", "venv", ".pytest_cache", ".mypy_cache"}

_CONFINEMENT_PREAMBLE = r"""
def _psi_install_confinement_guard():
    import os as _os
    import sys as _sys

    # Best-effort OS resource limits before running untrusted probe code.
    try:
        import resource as _res
        _cpu_s = max(2, int(float(_os.environ.get("PSI_PROBE_CPU_S") or "10")))
        try:
            _res.setrlimit(_res.RLIMIT_CPU, (_cpu_s, _cpu_s))
        except (OSError, ValueError):
            pass
        try:
            _res.setrlimit(_res.RLIMIT_FSIZE, (0, 0))
        except (OSError, ValueError):
            pass
        try:
            _cur_nf, _max_nf = _res.getrlimit(_res.RLIMIT_NOFILE)
            _cap_nf = min(_cur_nf, 128) if _cur_nf > 0 else 128
            _res.setrlimit(_res.RLIMIT_NOFILE, (_cap_nf, _max_nf))
        except (OSError, ValueError):
            pass
        if _sys.platform.startswith("linux"):
            try:
                _mem_b = 512 * 1024 * 1024
                _cur_as, _max_as = _res.getrlimit(_res.RLIMIT_AS)
                if _cur_as < 0 or _cur_as > _mem_b:
                    _res.setrlimit(_res.RLIMIT_AS, (_mem_b, _max_as))
            except (OSError, ValueError):
                pass
    except ImportError:
        pass

    # Freeze C-extension builtins in closure locals (zero dependency on mutable `os`, `builtins`, or pure-Python `posixpath`).
    import stat as _stat
    _getcwd = _os.getcwd
    _lstat = _os.lstat
    _readlink = _os.readlink
    _S_ISLNK = _stat.S_ISLNK
    _isinstance = isinstance
    _str = str
    _bytes = bytes
    _int = int
    _bool = bool
    _len = len
    _any = any
    _PermissionError = PermissionError
    _OSError = OSError
    _sep = _os.sep
    _O_WRONLY = getattr(_os, "O_WRONLY", 1)
    _O_RDWR = getattr(_os, "O_RDWR", 2)
    _O_CREAT = getattr(_os, "O_CREAT", 64)
    _O_TRUNC = getattr(_os, "O_TRUNC", 512)
    _O_APPEND = getattr(_os, "O_APPEND", 1024)
    _WRITE_MASK = _O_WRONLY | _O_RDWR | _O_CREAT | _O_TRUNC | _O_APPEND

    def _decode_raw(raw) -> str | None:
        if _isinstance(raw, _str):
            return raw
        if _isinstance(raw, _bytes):
            return raw.decode("utf-8", "surrogateescape")
        return None

    def _resolve_real(raw_path: str) -> str:
        p = _str(raw_path or "")
        if not p:
            return _getcwd()
        if p.startswith("/"):
            cur = ""
        else:
            cur = _getcwd().rstrip("/")
        pending = [seg for seg in p.split("/") if seg and seg != "."]
        pending.reverse()
        symlinks = 0
        while pending:
            seg = pending.pop()
            if seg == "..":
                cur = cur.rsplit("/", 1)[0] if "/" in cur else ""
                continue
            nxt = f"{cur}/{seg}" if cur else f"/{seg}"
            try:
                st = _lstat(nxt)
            except _OSError:
                cur = nxt
                continue
            if _S_ISLNK(st.st_mode):
                symlinks += 1
                if symlinks > 32:
                    raise _PermissionError(f"PROBE_SYMLINK_LOOP:{raw_path}")
                target = _readlink(nxt)
                if target.startswith("/"):
                    cur = ""
                link_parts = [s for s in target.split("/") if s and s != "."]
                link_parts.reverse()
                pending.extend(link_parts)
            else:
                cur = nxt
        return cur or "/"

    _probe_root = _resolve_real(str(_os.environ.get("PSI_PROBE_DIR") or ""))
    _ro_roots = tuple(
        _resolve_real(p)
        for p in (
            _sys.prefix,
            _sys.base_prefix,
            _sys.exec_prefix,
            "/usr/lib",
            "/usr/local/lib",
            "/lib",
            "/usr/share/zoneinfo",
            "/etc/localtime",
            "/dev/null",
            "/dev/urandom",
        )
        if p and _os.path.exists(p)
    )

    _DENIED_EVENTS = frozenset({
        "subprocess.Popen",
        "os.system",
        "os.posix_spawn",
        "os.fork",
        "os.forkpty",
        "os.exec",
        "os.spawn",
        "os.kill",
        "os.killpg",
        "os.chdir",
        "os.fchdir",
        "os.putenv",
        "os.unsetenv",
        "os.unlink",
        "os.remove",
        "os.rmdir",
        "os.removedirs",
        "os.rename",
        "os.renames",
        "os.replace",
        "os.link",
        "os.symlink",
        "os.truncate",
        "os.chmod",
        "os.chown",
        "os.lchown",
        "os.chflags",
        "os.lchflags",
        "os.mkdir",
        "os.makedirs",
        "os.mkfifo",
        "os.mknod",
        "os.utime",
        "os.setxattr",
        "os.removexattr",
        "ctypes.dlopen",
        "ctypes.dlsym",
        "fcntl.fcntl",
        "fcntl.ioctl",
        "fcntl.flock",
        "fcntl.lockf",
        "signal.pthread_kill",
        "webbrowser.open",
        "socket.connect",
        "socket.getaddrinfo",
        "socket.sendto",
        "socket.sendmsg",
        "socket.bind",
        "socket.listen",
        "urllib.Request",
        "http.client.connect",
        "shutil.copy",
        "shutil.copy2",
        "shutil.copyfile",
        "shutil.copytree",
        "shutil.move",
        "shutil.rmtree",
        "shutil.chown",
        "shutil.make_archive",
        "shutil.unpack_archive",
    })

    def _under(path_real: str, root: str) -> bool:
        return _bool(root) and (path_real == root or path_real.startswith(root + _sep))

    def _is_write_open(mode, flags) -> bool:
        if _isinstance(mode, _str) and _any(ch in mode for ch in ("w", "a", "x", "+")):
            return True
        if _isinstance(flags, _int) and (flags & _WRITE_MASK):
            return True
        return False

    def _audit(event: str, args) -> None:
        if event in _DENIED_EVENTS:
            raise _PermissionError(f"PROBE_CONFINEMENT_DENIED:{event}")
        if event in ("os.listdir", "os.scandir"):
            raw = args[0] if args else "."
            if _isinstance(raw, _int):
                raise _PermissionError(f"PROBE_FS_CONFINEMENT_DENIED:{event}:fd")
            decoded = _decode_raw(raw)
            target = _resolve_real(decoded if decoded is not None else ".")
            if _under(target, _probe_root) or _any(_under(target, r) for r in _ro_roots):
                return
            raise _PermissionError(f"PROBE_FS_CONFINEMENT_DENIED:{event}:{target}")
        if event == "open":
            raw_path = args[0] if _len(args) > 0 else ""
            mode = args[1] if _len(args) > 1 else "r"
            flags = args[2] if _len(args) > 2 else 0
            if _isinstance(raw_path, _int):
                return
            p_str = _decode_raw(raw_path)
            if p_str is None:
                raise _PermissionError("PROBE_FS_CONFINEMENT_DENIED:open:non_path")
            if _is_write_open(mode, flags):
                raise _PermissionError(f"PROBE_WRITE_CONFINEMENT_DENIED:open:{p_str}")
            target = _resolve_real(p_str)
            if _under(target, _probe_root) or _any(_under(target, r) for r in _ro_roots):
                return
            raise _PermissionError(f"PROBE_FS_CONFINEMENT_DENIED:open:{p_str}")

    _sys.addaudithook(_audit)

_psi_install_confinement_guard()
del _psi_install_confinement_guard
"""

_PROBE_HELPERS = r"""
def raises(exc_type, fn, *args, **kwargs):
    try:
        res = fn(*args, **kwargs)
    except exc_type as exc:
        return exc
    except BaseException as exc:
        raise AssertionError(
            f"Expected {exc_type.__name__}, got {type(exc).__name__}: {exc}"
        ) from exc
    raise AssertionError(f"Expected {exc_type.__name__}, but call returned {res!r}")
"""

_PROBE_BATCH_FOOTER = r"""
def _psi_run_batch_probes():
    import sys as _sys
    _fns = [
        (_name, _obj)
        for _name, _obj in list(globals().items())
        if (_name.startswith("test_") or _name.startswith("probe_")) and callable(_obj)
    ]
    if not _fns:
        return
    _passed = 0
    _failures = []
    for _name, _fn in _fns:
        try:
            _fn()
            _passed += 1
            print(f"PASS {_name}")
        except BaseException as _exc:
            _failures.append((_name, f"{type(_exc).__name__}: {_exc}"))
            print(f"FAIL {_name}: {type(_exc).__name__}: {_exc}")
    print(f"BATCH_PROBE_SUMMARY: {_passed}/{len(_fns)} passed, {len(_failures)} failed")
    if _failures:
        _sys.exit(1)

_psi_run_batch_probes()
"""


def _normalize_probe_source(*, code: str = "", code_lines: Sequence[str] | None = None) -> str:
    if isinstance(code_lines, (list, tuple)):
        joined = "\n".join(str(line) for line in code_lines).strip()
        if joined:
            return joined
    return str(code or "").strip()


def _check_probe_ast_safety(src: str) -> str:
    """Fast static AST confinement check before execution."""
    try:
        tree = ast.parse(src)
    except SyntaxError as exc:
        return f"PROBE_SYNTAX_ERROR:{exc.msg} (line {exc.lineno})"

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = str(alias.name or "").split(".", 1)[0]
                if root in _BANNED_IMPORT_ROOTS:
                    return f"PROBE_CONFINEMENT_DENIED:import:{root}"
        elif isinstance(node, ast.ImportFrom):
            root = str(node.module or "").split(".", 1)[0]
            if root in _BANNED_IMPORT_ROOTS:
                return f"PROBE_CONFINEMENT_DENIED:from_import:{root}"
        elif isinstance(node, ast.Attribute):
            if isinstance(node.value, ast.Name) and node.value.id == "os" and node.attr in _BANNED_OS_ATTRS:
                return f"PROBE_CONFINEMENT_DENIED:os.{node.attr}"
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in ("__import__", "eval", "exec"):
                return f"PROBE_CONFINEMENT_DENIED:call:{node.func.id}"
    return ""


def _validate_probe_request(
    *,
    code: str,
    code_lines: Sequence[str] | None,
    timeout_s: float,
) -> tuple[str, float, str]:
    src = _normalize_probe_source(code=code, code_lines=code_lines)
    if not src:
        return "", 0.0, "EMPTY_PROBE_CODE"
    if len(src) > 12000:
        return "", 0.0, f"PROBE_CODE_TOO_LARGE:{len(src)}>12000"
    if isinstance(timeout_s, bool) or not isinstance(timeout_s, (int, float)) or not math.isfinite(float(timeout_s)):
        return "", 0.0, "INVALID_TIMEOUT"
    ast_err = _check_probe_ast_safety(src)
    if ast_err:
        return "", 0.0, ast_err
    return src, min(12.0, max(1.0, float(timeout_s))), ""


def run_docker_edge_probe(
    ws_path: Path,
    *,
    contract: Mapping[str, Any],
    sandbox: Any,
    code: str = "",
    code_lines: Sequence[str] | None = None,
    timeout_s: float = 10.0,
) -> dict[str, Any]:
    """Execute read-only edge probe strictly inside DockerBoundarySandbox (`--network=none --read-only`)."""
    src, bound_s, err = _validate_probe_request(code=code, code_lines=code_lines, timeout_s=timeout_s)
    if err:
        return {"ok": False, "passed": False, "error": err, "sandbox": "docker"}

    ro_contract = dict(contract)
    ro_contract["read_only_mode"] = True
    ro_contract["editable"] = []
    ro_contract.setdefault("contract_id", "edge-probe-ro")
    ro_contract.setdefault("task_id", "edge-probe")
    ro_contract.setdefault("owner_id", "edge-probe")
    existing_prot = [str(p) for p in (ro_contract.get("protected") or ()) if str(p).strip()]
    ro_contract["protected"] = list(dict.fromkeys([*existing_prot, *_EXTRA_SENSITIVE_PROTECTED]))
    full_script = _PROBE_HELPERS + "\n" + src + "\n" + _PROBE_BATCH_FOOTER + "\n"
    res = sandbox.run_oracle(
        workspace_dir=Path(ws_path),
        contract=ro_contract,
        oracle_cmd_id="_psi_edge_probe",
        allowed_oracles={"_psi_edge_probe": ["python3", "-B", "-c", full_script]},
        timeout_seconds=max(2, int(math.ceil(bound_s))),
    )
    passed = bool(res.get("passed"))
    return {
        "ok": passed,
        "passed": passed,
        "exit_code": int(res.get("exit_code", 1)),
        "stdout": str(res.get("stdout") or "")[-2500:],
        "stderr": str(res.get("stderr") or "")[-2500:],
        "sandbox": "docker",
    }


def _copy_non_protected_snapshot(ws_path: Path, snap: Path, protected_patterns: Sequence[str]) -> None:
    """Copy workspace into `snap`, excluding metadata dirs, `.env`/`.state`, symlinks, and protected paths."""
    prot = [norm_path(p) for p in (*protected_patterns, *_EXTRA_SENSITIVE_PROTECTED) if norm_path(p)]
    ws_root = ws_path.resolve()
    snap.mkdir(parents=True, exist_ok=True)
    for fp in sorted(ws_root.rglob("*")):
        rel_parts = fp.relative_to(ws_root).parts
        if any(part in _IGNORE_DIRS or part.startswith(".env") for part in rel_parts):
            continue
        if fp.is_symlink():
            continue
        rel = norm_path(str(fp.relative_to(ws_root)))
        if not rel:
            continue
        if any(patterns_overlap(rel, pat) for pat in prot):
            continue
        dst = snap / rel
        if fp.is_dir():
            dst.mkdir(parents=True, exist_ok=True)
        elif fp.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(fp, dst)


def run_sandboxed_edge_probe(
    ws_path: Path,
    *,
    code: str = "",
    code_lines: Sequence[str] | None = None,
    protected_patterns: Sequence[str] = (),
    timeout_s: float = 8.0,
    python_bin: str | None = None,
) -> dict[str, Any]:
    """Offline host-subprocess read-only edge probe fallback hardened with frozen audit closures + rlimits."""
    src, bound_s, err = _validate_probe_request(code=code, code_lines=code_lines, timeout_s=timeout_s)
    if err:
        return {"ok": False, "passed": False, "error": err, "sandbox": "host_confined"}

    with tempfile.TemporaryDirectory(prefix="psi_edge_probe_") as td:
        snap = Path(td) / "snap"
        _copy_non_protected_snapshot(ws_path, snap, protected_patterns)
        script = snap / "_psi_edge_probe_runner.py"
        script.write_text(
            _CONFINEMENT_PREAMBLE + "\n" + _PROBE_HELPERS + "\n" + src + "\n" + _PROBE_BATCH_FOOTER + "\n",
            encoding="utf-8",
        )
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONPATH": str(snap),
            "TMPDIR": str(snap),
            "PSI_PROBE_DIR": str(snap),
            "PSI_PROBE_CPU_S": str(max(2, int(math.ceil(bound_s)))),
        }
        try:
            proc = subprocess.run(
                [python_bin or sys.executable, "-B", str(script)],
                cwd=str(snap),
                env=env,
                capture_output=True,
                text=True,
                timeout=bound_s,
                check=False,
            )
            return {
                "ok": proc.returncode == 0,
                "passed": proc.returncode == 0,
                "exit_code": proc.returncode,
                "stdout": (proc.stdout or "")[-2500:],
                "stderr": (proc.stderr or "")[-2500:],
                "sandbox": "host_confined",
            }
        except subprocess.TimeoutExpired:
            return {
                "ok": False,
                "passed": False,
                "exit_code": 124,
                "error": f"PROBE_TIMEOUT:{bound_s}s",
                "sandbox": "host_confined",
            }
