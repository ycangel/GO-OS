"""Zero-PII Human Architecture Veto Ledger (`go_os_guard.veto_ledger`).

Captures structured records of human architectural vetoes ("what bad proposal was rejected,
why, and what direction replaced it") — the highest-signal negative calibration fuel for
future Verifier/Judge models and Stage-1 deterministic AST rule compilation.

Pure Python stdlib, atomic temp-file + `os.replace` writes, Fail-Closed `leak_guard` gate.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile
from typing import Any, Mapping, Sequence

from go_os_guard.public_leak_guard import scan_text

VALID_VETO_CATEGORIES = frozenset({
    "over_engineering",
    "premature_abstraction",
    "security_boundary",
    "fake_green_or_cheat",
    "contract_drift",
    "scope_creep",
    "performance_trap",
    "false_positive_noise",
    "other",
})
VALID_VETO_SEVERITIES = frozenset({"P0", "P1", "P2"})


def _now_iso() -> str:
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def validate_veto_entry(
    entry: Mapping[str, Any],
    *,
    extra_forbidden_terms: Sequence[str] = (),
) -> list[str]:
    """Fail-closed schema + zero-leak validation for a human architecture veto record."""
    errors: list[str] = []
    for req in ("proposal_summary", "rejected_reason", "preferred_direction"):
        val = str(entry.get(req) or "").strip()
        if len(val) < 12:
            errors.append(f"TOO_SHORT_OR_MISSING:{req}")

    cat = str(entry.get("category") or "other").strip().lower()
    if cat not in VALID_VETO_CATEGORIES:
        errors.append(f"INVALID_CATEGORY:{cat}")

    sev = str(entry.get("severity") or "P1").strip().upper()
    if sev not in VALID_VETO_SEVERITIES:
        errors.append(f"INVALID_SEVERITY:{sev}")

    blob = "\n".join(
        str(entry.get(k) or "")
        for k in ("proposal_summary", "rejected_reason", "preferred_direction", "subsystem_archetype", "distilled_to_rule_id", "notes")
    )
    for finding in scan_text(blob, source="veto_ledger", extra_forbidden_terms=extra_forbidden_terms):
        errors.append(f"LEAK_GUARD:{finding['rule']}")

    return sorted(set(errors))


def load_vetoes(path: Path) -> list[dict[str, Any]]:
    fp = Path(path)
    if not fp.is_file():
        return []
    return [json.loads(ln) for ln in fp.read_text(encoding="utf-8").splitlines() if ln.strip()]


def _save_vetoes_atomic(path: Path, rows: Sequence[Mapping[str, Any]]) -> None:
    fp = Path(path)
    fp.parent.mkdir(parents=True, exist_ok=True)
    body = "\n".join(json.dumps(dict(r), ensure_ascii=False) for r in rows)
    payload = body + ("\n" if body else "")
    fd, tmp_name = tempfile.mkstemp(dir=str(fp.parent), prefix=f".{fp.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, fp)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def record_human_veto(
    path: Path,
    *,
    proposal_summary: str,
    rejected_reason: str,
    preferred_direction: str,
    category: str = "other",
    severity: str = "P1",
    subsystem_archetype: str = "general",
    distilled_to_rule_id: str = "",
    notes: str = "",
    extra_forbidden_terms: Sequence[str] = (),
) -> dict[str, Any]:
    """Append a validated, zero-leak human architecture veto record atomically."""
    raw_entry = {
        "proposal_summary": str(proposal_summary or "").strip(),
        "rejected_reason": str(rejected_reason or "").strip(),
        "preferred_direction": str(preferred_direction or "").strip(),
        "category": str(category or "other").strip().lower(),
        "severity": str(severity or "P1").strip().upper(),
        "subsystem_archetype": str(subsystem_archetype or "general").strip(),
        "distilled_to_rule_id": str(distilled_to_rule_id or "").strip(),
        "notes": str(notes or "").strip(),
    }
    errs = validate_veto_entry(raw_entry, extra_forbidden_terms=extra_forbidden_terms)
    if errs:
        return {"ok": False, "error": "VETO_VALIDATION_FAILED", "reasons": errs}

    rows = load_vetoes(path)
    sig_src = f"{raw_entry['category']}|{raw_entry['proposal_summary']}|{raw_entry['rejected_reason']}"
    veto_id = "VETO-" + hashlib.sha256(sig_src.encode("utf-8")).hexdigest()[:8].upper()
    existing = next((r for r in rows if r.get("veto_id") == veto_id), None)
    if existing is not None:
        updated = False
        new_rule = raw_entry["distilled_to_rule_id"]
        if new_rule and new_rule != str(existing.get("distilled_to_rule_id") or "").strip():
            existing["distilled_to_rule_id"] = new_rule
            existing["distilled_at"] = _now_iso()
            updated = True
        if raw_entry["preferred_direction"] and raw_entry["preferred_direction"] != str(existing.get("preferred_direction") or "").strip():
            existing["preferred_direction"] = raw_entry["preferred_direction"]
            updated = True
        if raw_entry["notes"] and raw_entry["notes"] != str(existing.get("notes") or "").strip():
            existing["notes"] = raw_entry["notes"]
            updated = True
        if updated:
            existing["updated_at"] = _now_iso()
            _save_vetoes_atomic(path, rows)
        return {
            "ok": True,
            "deduplicated": True,
            "updated": updated,
            "veto_id": veto_id,
            "total_vetoes": len(rows),
            "record": existing,
        }

    record = {
        "schema_version": "go_os.human_veto.v1",
        "veto_id": veto_id,
        "recorded_at": _now_iso(),
        **raw_entry,
    }
    rows.append(record)
    _save_vetoes_atomic(path, rows)
    return {"ok": True, "deduplicated": False, "updated": False, "veto_id": veto_id, "total_vetoes": len(rows), "record": record}


def mark_veto_distilled(
    path: Path,
    *,
    veto_id: str,
    rule_id: str,
    notes: str = "",
    extra_forbidden_terms: Sequence[str] = (),
) -> dict[str, Any]:
    """Attach a deterministic rule ID to an existing human veto record (with zero-leak check)."""
    vid = str(veto_id or "").strip()
    rid = str(rule_id or "").strip()
    note_clean = str(notes or "").strip()
    if not vid or not rid:
        return {"ok": False, "error": "MISSING_VETO_OR_RULE_ID"}

    blob = f"{rid}\n{note_clean}"
    errs: list[str] = []
    for finding in scan_text(blob, source="veto_ledger", extra_forbidden_terms=extra_forbidden_terms):
        errs.append(f"LEAK_GUARD:{finding['rule']}")
    if errs:
        return {"ok": False, "error": "VETO_VALIDATION_FAILED", "reasons": sorted(set(errs))}

    rows = load_vetoes(path)
    target = next((r for r in rows if str(r.get("veto_id") or "") == vid), None)
    if target is None:
        return {"ok": False, "error": "VETO_NOT_FOUND", "veto_id": vid}
    target["distilled_to_rule_id"] = rid
    target["distilled_at"] = _now_iso()
    target["updated_at"] = _now_iso()
    if note_clean:
        target["notes"] = note_clean
    _save_vetoes_atomic(path, rows)
    return {"ok": True, "veto_id": vid, "distilled_to_rule_id": rid, "record": target}


def summarize_veto_ledger(path: Path) -> dict[str, Any]:
    """Summarize human vetoes by category, severity, and AST/rule distillation coverage."""
    rows = load_vetoes(path)
    by_cat: dict[str, int] = {}
    by_sev: dict[str, int] = {}
    distilled = 0
    for r in rows:
        cat = str(r.get("category") or "other")
        sev = str(r.get("severity") or "P1")
        by_cat[cat] = by_cat.get(cat, 0) + 1
        by_sev[sev] = by_sev.get(sev, 0) + 1
        if str(r.get("distilled_to_rule_id") or "").strip():
            distilled += 1
    total = len(rows)
    return {
        "total_vetoes": total,
        "distilled_to_deterministic_rule": distilled,
        "undistilled_backlog": total - distilled,
        "by_category": dict(sorted(by_cat.items())),
        "by_severity": dict(sorted(by_sev.items())),
        "recent_vetoes": rows[-5:],
    }
