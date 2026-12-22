"""Fail-closed path normalization, traversal checks, and conservative glob overlap detection.

Preserves exact GO OS v4.0/v4.1 semantics:
  - Rejects ``..`` traversal segments and leading ``/`` or Windows drive roots.
  - Preserves leading dots on dotfiles (``.env``, ``.github/workflows/*``).
  - Strips only repeated leading ``./`` prefixes.
"""
from __future__ import annotations

from fnmatch import fnmatch
from pathlib import PurePosixPath
import re

_WIN_DRIVE_RE = re.compile(r"^[A-Za-z]:/")


def norm_path(path_str: str) -> str:
    """Strip only repeated leading './' prefixes without mangling dotfiles or '../'."""
    s = str(path_str or "").strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    return s


def check_unsafe_path(path_str: str) -> str | None:
    """Return a failure reason code if path/glob uses empty, absolute, or '..' traversal."""
    s = norm_path(path_str)
    if not s:
        return "EMPTY_PATH"
    if s.startswith("/") or _WIN_DRIVE_RE.match(s):
        return "ABSOLUTE_PATH_FORBIDDEN"
    if ".." in PurePosixPath(s).parts:
        return "PATH_TRAVERSAL_FORBIDDEN"
    return None


def patterns_overlap(p1: str, p2: str) -> bool:
    """Conservative overlap check between two concrete paths or fnmatch globs."""
    a, b = norm_path(p1), norm_path(p2)
    if not a or not b:
        return False
    if a == b:
        return True
    if fnmatch(a, b) or fnmatch(b, a):
        return True
    has_glob_a = any(ch in a for ch in "*?[")
    has_glob_b = any(ch in b for ch in "*?[")
    if has_glob_a and has_glob_b:
        prefix_a = a.split("*", 1)[0].split("?", 1)[0].split("[", 1)[0]
        prefix_b = b.split("*", 1)[0].split("?", 1)[0].split("[", 1)[0]
        if not prefix_a or not prefix_b:
            return True
        if prefix_a.startswith(prefix_b) or prefix_b.startswith(prefix_a):
            return True
    return False
