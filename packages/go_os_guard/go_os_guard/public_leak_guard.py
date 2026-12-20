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
_SKIP_DIRS = frozenset({
    ".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".state", ".venv", "venv", "node_modules", "build", "dist",
})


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


def scan_repository(
    repo_root: Path,
    *,
    extra_forbidden_terms: Sequence[str] = (),
    allowed_emails: Sequence[str] = (),
) -> list[dict[str, Any]]:
    """Scan source/config/doc files in `repo_root` (fail-closed on missing target; skips symlinks)."""
    root = Path(repo_root).expanduser().resolve()
    if not root.exists():
        return [{
            "source": str(root),
            "line": 1,
            "rule": "target_missing",
            "match": str(repo_root),
        }]
    findings: list[dict[str, Any]] = []
    files = [root] if root.is_file() else sorted(root.rglob("*"))
    for path in files:
        if path.is_symlink() or (root.is_dir() and not _is_confined_no_symlink(root, path)):
            continue
        if not path.is_file():
            continue
        if any(part in _SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() not in _SCAN_EXTS and path.name not in ("VERSION",):
            continue
        rel = path.relative_to(root).as_posix() if root.is_dir() else path.name
        if rel.endswith("go_os_guard/public_leak_guard.py"):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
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
