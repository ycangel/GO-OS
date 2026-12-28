"""Fail-Closed Secret, PII, Personal-Path & Custom-Term Release Leak Guard (`go_os_guard.public_leak_guard`).

Pure Python stdlib. Designed for CI gates and pre-publication public-release audits:
  - Blocks hardcoded local home paths (`/Users/<name>/...`, `/home/<name>/...`, `C:\\Users\\...`)
  - Blocks common API keys, Bearer tokens, and PEM private keys
  - Blocks non-loopback / non-RFC5737 IPv4 addresses
  - Blocks non-example email addresses (`@example.com`, `@example.org`, `@users.noreply.github.com` allowed)
  - Supports caller-supplied forbidden terms (`extra_forbidden_terms`) for private org/customer identifiers
"""
from __future__ import annotations

from pathlib import Path
import re
import subprocess
from typing import Any, Sequence

_FORBIDDEN_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("personal_home_path", re.compile(r"(?:/Users/[A-Za-z0-9._-]+/|/home/[A-Za-z0-9._-]+/|C:\\\\Users\\\\[A-Za-z0-9._-]+\\\\)")),
    ("secret_token", re.compile(r"(?:sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|Bearer\s+(?=[A-Za-z0-9._-]*[0-9A-Z.])[A-Za-z0-9._-]{16,}(?!\s*=))")),
    ("private_key_header", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("non_example_email", re.compile(r"\b[A-Za-z0-9._%+-]+@(?!example\.com\b|example\.org\b|users\.noreply\.github\.com\b)[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
)

_IPV4_RE = re.compile(r"\b(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})\b")
_ALLOWED_IPV4_PREFIXES = ("127.", "0.0.0.0", "192.0.2.", "198.51.100.", "203.0.113.")

_SCAN_EXTS = frozenset({
    ".py", ".md", ".json", ".jsonl", ".yml", ".yaml", ".toml", ".txt", ".sh",
    ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".sql",
})
_COMPILED_CACHE_EXTS = frozenset({".pyc", ".pyo", ".pyd"})
_COMPILED_CACHE_DIRS = frozenset({"__pycache__", ".pytest_cache", ".mypy_cache"})
_SKIP_DIRS = frozenset({
    ".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".state", ".venv", "venv", "node_modules", "build", "dist",
})
_PRINTABLE_BYTES_RE = re.compile(rb"[\x20-\x7e]{6,}")
_MAX_BINARY_SCAN_BYTES = 5 * 1024 * 1024


def _is_disallowed_ip(match: re.Match[str]) -> bool:
    ip = match.group(0)
    octets = [int(match.group(i)) for i in range(1, 5)]
    if any(o > 255 for o in octets):
        return False
    if ip.startswith(_ALLOWED_IPV4_PREFIXES):
        return False
    return True


def _is_confined_no_symlink(root: Path, candidate: Path) -> bool:
    try:
        rel = candidate.relative_to(root)
    except ValueError:
        return False
    cur = root
    for part in rel.parts:
        cur = cur / part
        if cur.is_symlink():
            return False
    try:
        return candidate.resolve().is_relative_to(root)
    except OSError:
        return False


def scan_text(
    text: str,
    *,
    source: str = "<memory>",
    extra_forbidden_terms: Sequence[str] = (),
    allowed_emails: Sequence[str] = (),
) -> list[dict[str, Any]]:
    """Scan text for leaked secrets, personal paths, real IPs, emails, or custom forbidden terms."""
    findings: list[dict[str, Any]] = []
    custom_terms = [str(t).strip() for t in (extra_forbidden_terms or ()) if str(t).strip()]
    allowed_email_set = {str(e).strip().lower() for e in (allowed_emails or ()) if str(e).strip()}
    for lineno, line in enumerate(text.splitlines(), start=1):
        for label, pat in _FORBIDDEN_PATTERNS:
            for m in pat.finditer(line):
                matched = m.group(0)
                if label == "non_example_email" and matched.lower() in allowed_email_set:
                    continue
                findings.append({
                    "source": source,
                    "line": lineno,
                    "rule": label,
                    "match": matched,
                })
        for ip_m in _IPV4_RE.finditer(line):
            if _is_disallowed_ip(ip_m):
                findings.append({
                    "source": source,
                    "line": lineno,
                    "rule": "real_ipv4_address",
                    "match": ip_m.group(0),
                })
        if custom_terms:
            low = line.lower()
            for term in custom_terms:
                if term.lower() in low:
                    findings.append({
                        "source": source,
                        "line": lineno,
                        "rule": "custom_forbidden_term",
                        "match": term,
                    })
    return findings


def scan_binary_bytes(
    raw: bytes,
    *,
    source: str = "<binary>",
    extra_forbidden_terms: Sequence[str] = (),
    allowed_emails: Sequence[str] = (),
) -> list[dict[str, Any]]:
    """Extract printable ASCII runs from binary bytes (e.g. `.pyc` bytecode) and scan for leaks."""
    if not raw:
        return []
    chunks = [m.group(0).decode("ascii", errors="ignore") for m in _PRINTABLE_BYTES_RE.finditer(raw)]
    if not chunks:
        return []
    return scan_text(
        "\n".join(chunks),
        source=source,
        extra_forbidden_terms=extra_forbidden_terms,
        allowed_emails=allowed_emails,
    )


def _list_git_tracked_files(root: Path) -> tuple[list[Path] | None, str | None]:
    try:
        proc = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=str(root),
            check=False,
            capture_output=True,
            timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, str(exc)
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip() or f"returncode={proc.returncode}"
        return None, err
    paths: list[Path] = []
    for raw_rel in proc.stdout.split(b"\x00"):
        if not raw_rel:
            continue
        rel_str = raw_rel.decode("utf-8", errors="surrogateescape")
        paths.append(root / rel_str)
    return sorted(paths), None


def _is_compiled_cache_path(rel_parts: tuple[str, ...], suffix: str) -> bool:
    return (suffix.lower() in _COMPILED_CACHE_EXTS) or any(part in _COMPILED_CACHE_DIRS for part in rel_parts)


def scan_repository(
    repo_root: Path,
    *,
    extra_forbidden_terms: Sequence[str] = (),
    allowed_emails: Sequence[str] = (),
    tracked_only: bool = False,
    reject_compiled_artifacts: bool = False,
) -> list[dict[str, Any]]:
    """Scan source/config/doc/compiled files in `repo_root` (fail-closed on missing target; skips symlinks).

    - Single `.pyc`/`.pyo`/`.pyd` file targets ALWAYS fail closed (`compiled_artifact`) and have raw bytes scanned.
    - `tracked_only=True` inspects every git-tracked file via `git ls-files -z` (never skipping caches or binaries).
    - `reject_compiled_artifacts=True` fails closed on any `.pyc`/`.pyo`/`.pyd` or `__pycache__` artifact in a directory tree.
    """
    root = Path(repo_root).expanduser().resolve()
    if not root.exists():
        return [{
            "source": str(root),
            "line": 1,
            "rule": "target_missing",
            "match": str(repo_root),
        }]

    findings: list[dict[str, Any]] = []
    if root.is_file():
        files = [root]
    elif tracked_only:
        tracked, err = _list_git_tracked_files(root)
        if tracked is None:
            return [{
                "source": str(root),
                "line": 1,
                "rule": "git_tracked_list_failed",
                "match": str(err or "git ls-files failed"),
            }]
        files = tracked
    else:
        files = sorted(root.rglob("*"))

    skip_dirs = (_SKIP_DIRS - _COMPILED_CACHE_DIRS) if (tracked_only or reject_compiled_artifacts) else _SKIP_DIRS

    for path in files:
        if path.is_symlink() or (root.is_dir() and not _is_confined_no_symlink(root, path)):
            continue
        if not path.is_file():
            continue
        rel_path = path.relative_to(root) if root.is_dir() else Path(path.name)
        rel = rel_path.as_posix()
        rel_parts = rel_path.parts
        if not tracked_only and root.is_dir() and any(part in skip_dirs for part in rel_parts):
            continue
        if rel.endswith("go_os_guard/public_leak_guard.py"):
            continue

        is_compiled = _is_compiled_cache_path(rel_parts, path.suffix)
        if is_compiled and (root.is_file() or tracked_only or reject_compiled_artifacts or path.suffix.lower() in _COMPILED_CACHE_EXTS):
            findings.append({
                "source": rel,
                "line": 1,
                "rule": "compiled_artifact",
                "match": rel,
            })
            try:
                raw = path.read_bytes()[:_MAX_BINARY_SCAN_BYTES]
            except OSError:
                raw = b""
            findings.extend(
                scan_binary_bytes(
                    raw,
                    source=rel,
                    extra_forbidden_terms=extra_forbidden_terms,
                    allowed_emails=allowed_emails,
                )
            )
            continue

        if not tracked_only and not root.is_file() and path.suffix.lower() not in _SCAN_EXTS and path.name not in ("VERSION",):
            continue

        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            if tracked_only or root.is_file():
                try:
                    raw = path.read_bytes()[:_MAX_BINARY_SCAN_BYTES]
                except OSError:
                    continue
                findings.extend(
                    scan_binary_bytes(
                        raw,
                        source=rel,
                        extra_forbidden_terms=extra_forbidden_terms,
                        allowed_emails=allowed_emails,
                    )
                )
            continue
        except OSError:
            continue

        if tracked_only and path.suffix.lower() not in _SCAN_EXTS and path.name not in ("VERSION", ".gitignore"):
            # Tracked text file outside primary code extensions (e.g. .svg/.html/.css): still scan for secrets/paths!
            findings.extend(
                scan_text(
                    text,
                    source=rel,
                    extra_forbidden_terms=extra_forbidden_terms,
                    allowed_emails=allowed_emails,
                )
            )
            continue

        findings.extend(
            scan_text(
                text,
                source=rel,
                extra_forbidden_terms=extra_forbidden_terms,
                allowed_emails=allowed_emails,
            )
        )
    return findings
