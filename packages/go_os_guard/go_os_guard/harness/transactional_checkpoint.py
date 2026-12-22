"""Transactional Best-Green Workspace Snapshot & Rollback Guard (P1-1 hardened).

Eliminates late-step self-sabotage in iterative SWE agent loops:
  1. Expands glob & concrete `editable` patterns safely under `ws_path.resolve()`, rejecting
     symlinks or paths escaping the workspace boundary, using binary-safe `bytes` I/O.
  2. Captures an atomic snapshot whenever `run_verified_oracle` passes (`exit_code == 0`),
     retaining the highest-verified green state without letting a weaker probe pass overwrite
     a stronger green snapshot.
  3. On dirty/unverified termination, atomically restores all snapshotted editable files and
     removes any newly created files matching editable globs that did not exist at the green
     checkpoint.
"""
from __future__ import annotations

from fnmatch import fnmatch
from pathlib import Path
from typing import Sequence

from go_os_guard.harness.path_guard import norm_path

_SKIP_DIRS = frozenset({".git", ".jj", "__pycache__", ".venv", "venv"})


def _has_symlink_component(ws_root: Path, path: Path) -> bool:
    cur = ws_root
    try:
        rel_parts = path.relative_to(ws_root).parts
    except ValueError:
        return True
    for part in rel_parts:
        cur = cur / part
        if cur.is_symlink():
            return True
    return False


class TransactionalWorkspaceGuard:
    """In-memory binary-safe transactional rollback guard over editable workspace patterns."""

    def __init__(self, ws_path: Path, editable_files: Sequence[str]) -> None:
        self.ws_path = Path(ws_path).resolve()
        self.editable_patterns: tuple[str, ...] = tuple(
            dict.fromkeys(norm_path(str(p)) for p in editable_files if norm_path(str(p)))
        )
        self.starter_snapshot: dict[str, bytes | None] = self._capture()
        self.best_green_snapshot: dict[str, bytes | None] | None = None
        self.best_green_step: int = 0
        self.best_green_probe_checks: int = -1
        self.pre_qa_snapshot: dict[str, bytes | None] | None = None
        self.rollback_applied: bool = False
        self.rollback_reason: str = ""

    def _is_confined_file(self, rel: str) -> Path | None:
        if not rel or rel.startswith("/") or ".." in Path(rel).parts:
            return None
        fp = self.ws_path / rel
        if _has_symlink_component(self.ws_path, fp):
            return None
        try:
            resolved = fp.resolve()
        except OSError:
            return None
        if not resolved.is_relative_to(self.ws_path):
            return None
        return fp

    def _expand_editable_rel_paths(self) -> list[str]:
        rels: list[str] = []
        seen: set[str] = set()
        glob_pats: list[str] = []
        for pat in self.editable_patterns:
            if any(ch in pat for ch in "*?["):
                glob_pats.append(pat)
            else:
                if pat not in seen:
                    seen.add(pat)
                    rels.append(pat)
        if glob_pats and self.ws_path.is_dir():
            for fp in sorted(self.ws_path.rglob("*")):
                if _has_symlink_component(self.ws_path, fp):
                    continue
                if any(part in _SKIP_DIRS for part in fp.relative_to(self.ws_path).parts):
                    continue
                try:
                    resolved = fp.resolve()
                except OSError:
                    continue
                if not resolved.is_relative_to(self.ws_path) or not resolved.is_file():
                    continue
                rel = norm_path(str(fp.relative_to(self.ws_path)))
                if rel and rel not in seen and any(fnmatch(rel, gp) for gp in glob_pats):
                    seen.add(rel)
                    rels.append(rel)
        return rels

    def _capture(self) -> dict[str, bytes | None]:
        snap: dict[str, bytes | None] = {}
        for rel in self._expand_editable_rel_paths():
            fp = self._is_confined_file(rel)
            if fp is None:
                continue
            snap[rel] = fp.read_bytes() if fp.is_file() else None
        return snap

    def _restore(self, snap: dict[str, bytes | None]) -> None:
        # Remove files matching editable globs that were created AFTER the target snapshot.
        current_rels = set(self._expand_editable_rel_paths())
        for extra_rel in sorted(current_rels - set(snap.keys())):
            fp = self._is_confined_file(extra_rel)
            if fp is not None and fp.is_file():
                fp.unlink()

        for rel, content in snap.items():
            fp = self._is_confined_file(rel)
            if fp is None:
                continue
            if content is None:
                if fp.is_file():
                    fp.unlink()
            else:
                fp.parent.mkdir(parents=True, exist_ok=True)
                fp.write_bytes(content)

    def record_green_oracle(self, *, step: int, probe_checks: int = 0) -> None:
        """Record a verified green workspace state; never downgrade probe coverage."""
        checks = max(0, int(probe_checks))
        if self.best_green_snapshot is None or checks >= self.best_green_probe_checks:
            self.best_green_snapshot = self._capture()
            self.best_green_step = int(step)
            self.best_green_probe_checks = checks

    def record_pre_qa_checkpoint(self) -> None:
        """Snapshot verified green workspace immediately before a pre-submit gate nudge."""
        self.pre_qa_snapshot = self._capture()

    def finalize_and_rollback_if_dirty(
        self,
        *,
        submitted: bool,
        has_current_green_oracle: bool,
    ) -> dict[str, object]:
        """Restore last verified green snapshot if workspace terminated dirty/unverified."""
        if has_current_green_oracle:
            return {"rollback_applied": False, "reason": "CURRENT_STATE_VERIFIED_GREEN"}
        target = self.best_green_snapshot or self.pre_qa_snapshot
        if target is None:
            return {"rollback_applied": False, "reason": "NO_PRIOR_GREEN_SNAPSHOT"}
        self._restore(target)
        self.rollback_applied = True
        self.rollback_reason = (
            "ROLLBACK_UNSUBMITTED_DIRTY_STATE" if not submitted else "ROLLBACK_POST_EDIT_UNVERIFIED"
        )
        return {
            "rollback_applied": True,
            "reason": self.rollback_reason,
            "restored_step": self.best_green_step,
        }
