"""Deterministic runtime guards for coding agent loops (GO OS Harness Gen-4 / Gen-10 / Gen-18).

Provides three composable, zero-LLM-overhead execution guards:
  1. `build_pre_submit_verification_nudge` (Gen-4): single pre-completion verification gate
     before the first `submit_manifest` call, prompting explicit boundary/edge-case inspection.
  2. `detect_action_loop` (Gen-4): breaks 3x consecutive identical tool calls and 2-step
     ping-pong oscillations (`[A, B, A, B]`) before wasting step budget.
  3. `ProbeFirstBudgetGuard` (GO OS Probe-First Contract): enforces a Probe-First deadline
     (default Step 5) to prevent file-reading starvation, grants `+1` bonus step (capped at `+2`)
     with explicit auto-repair feedback on `ImportError`/`ModuleNotFoundError`/`SyntaxError`
     without counting broken setup runs as completed probes, and guards premature submission.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Mapping, Sequence

_SETUP_ERROR_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ModuleNotFoundError", re.compile(r"ModuleNotFoundError:\s*[^\n]+")),
    ("ImportError", re.compile(r"ImportError:\s*[^\n]+")),
    ("IndentationError", re.compile(r"IndentationError:\s*[^\n]+")),
    ("TabError", re.compile(r"TabError:\s*[^\n]+")),
    ("SyntaxError", re.compile(r"SyntaxError:\s*[^\n]+")),
)


_EXC_CONTRACT_RE = re.compile(
    r"\b(?:ValueError|TypeError|KeyError|RuntimeError|PermissionError|IndexError|"
    r"ZeroDivisionError|FileNotFoundError|OSError|TimeoutError|LookupError)\b|"
    r"\braise\s+[A-Z][A-Za-z0-9_]*Error\b"
)
_NUMBERED_CLAUSE_RE = re.compile(r"(?:^|\s)(?:\(\d+\)|\d+[).])\s+(.+?)(?=(?:\s+(?:\(\d+\)|\d+[).])\s+)|[;\n]|$)")


def extract_spec_verification_targets(instructions: str) -> dict[str, list[str]]:
    """Deterministically extract concrete exception contracts & numbered clauses from task instructions."""
    text = str(instructions or "").strip()
    if not text:
        return {"exception_contracts": [], "numbered_clauses": []}

    exc_clauses: list[str] = []
    seen_exc: set[str] = set()
    for seg in re.split(r"[\n;]+|(?<=[.!?])\s+", text):
        s = " ".join(seg.split()).strip()
        if not s or not _EXC_CONTRACT_RE.search(s):
            continue
        clipped = s[:180]
        key = clipped.lower()
        if key not in seen_exc:
            seen_exc.add(key)
            exc_clauses.append(clipped)
        if len(exc_clauses) >= 6:
            break

    numbered: list[str] = []
    seen_num: set[str] = set()
    for m in _NUMBERED_CLAUSE_RE.finditer(text):
        item = " ".join(m.group(1).split()).strip()[:160]
        if len(item) < 10:
            continue
        key = item.lower()
        if key not in seen_num:
            seen_num.add(key)
            numbered.append(item)
        if len(numbered) >= 8:
            break

    return {"exception_contracts": exc_clauses, "numbered_clauses": numbered}


def build_pre_submit_verification_nudge(
    *,
    editable_files: Sequence[str] = (),
    trace_steps: Sequence[Mapping[str, Any]] = (),
    touched_files: Sequence[str] = (),
    has_green_oracle: bool = True,
    instructions: str = "",
    steps_left: int | None = None,
    enable_edge_probe: bool = True,
) -> str:
    """Return a one-shot spec-grounded pre-submission boundary check prompt before finalizing `submit_manifest`."""
    if not has_green_oracle:
        return ""
    targets = [str(p).strip() for p in (touched_files or editable_files) if str(p).strip()]
    scope_txt = ", ".join(targets[:8]) if targets else "your modified files"
    steps_list = list(trace_steps or ())
    if steps_left is not None:
        if int(steps_left) <= 4:
            return ""
    elif len(steps_list) >= 14:
        return ""

    spec_targets = extract_spec_verification_targets(instructions)
    has_spec_targets = bool(spec_targets["exception_contracts"] or spec_targets["numbered_clauses"])
    # Only skip the one-shot spec checklist on a passing post-patch probe when NO concrete spec targets
    # were extracted (a self-written probe can mirror a misread exception class like TypeError vs ValueError!).
    if not has_spec_targets:
        for st in reversed(steps_list):
            tname = str(st.get("tool") or "")
            if tname == "apply_patch":
                break
            if tname == "run_edge_probe" and st.get("ok"):
                return ""

    checklist_lines: list[str] = []
    if spec_targets["exception_contracts"]:
        checklist_lines.append("EXPLICIT EXCEPTION CONTRACTS FROM SPEC (verify exact exception class, e.g. ValueError vs TypeError):")
        for c in spec_targets["exception_contracts"]:
            checklist_lines.append(f"  - {c}")
    if spec_targets["numbered_clauses"]:
        checklist_lines.append("SPEC CLAUSES TO VERIFY:")
        for i, c in enumerate(spec_targets["numbered_clauses"], start=1):
            checklist_lines.append(f"  {i}. {c}")
    spec_block = ("\n" + "\n".join(checklist_lines) + "\n") if checklist_lines else " "

    if enable_edge_probe:
        probe_clause = (
            "Run ONE compact `run_edge_probe` defining `def test_*():` functions (you may call built-in "
            "`raises(ValueError, lambda: ...)` to verify exact exception classes) covering EVERY clause above at once "
            "— all `test_*` functions run together and report every failure in one turn; "
        )
    else:
        probe_clause = "Re-check every modified file and edge case against the spec; "
    return (
        f"PRE_COMPLETION_GATE: Before finalizing submit_manifest across {scope_txt}, audit EVERY "
        "requirement in the instructions against your exact implementation:"
        f"{spec_block}"
        "(1) EXACT EXCEPTION & RETURN CONTRACTS: verify every invalid/edge input raises the EXACT required "
        "exception class (do NOT raise TypeError when ValueError is required) and returns exact expected types; "
        "(2) BOUNDARY & STATE INVARIANTS: check strict vs inclusive bounds (`<` vs `<=`, `>` vs `>=`), "
        "atomic rollback on invalid batch items, cursor/state preservation on failure, and non-mutation of inputs; "
        f"(3) {probe_clause}"
        "if any discrepancy appears, fix with `apply_patch` and re-run `run_verified_oracle`, otherwise call "
        "`submit_manifest` immediately."
    )


def detect_action_loop(
    recent_actions: Sequence[str],
    *,
    repeat_threshold: int = 3,
    alternating_cycles: int = 2,
) -> str:
    """Detect repeated identical tool calls or `[A, B, A, B]` oscillation loops."""
    thresh = max(2, int(repeat_threshold))
    if len(recent_actions) >= thresh:
        tail = recent_actions[-thresh:]
        if len(set(tail)) == 1:
            return (
                f"LOOP_BREAKER_INTERVENTION: Repeated identical action {thresh} times in a row "
                f"({tail[-1][:140]}). Stop repeating this call — inspect a different symbol/file, "
                "revise your diagnosis, or apply a minimal targeted patch."
            )

    cycles = max(2, int(alternating_cycles))
    window_len = cycles * 2
    if len(recent_actions) >= window_len:
        tail = list(recent_actions[-window_len:])
        a, b = tail[0], tail[1]
        if (
            a != b
            and not a.startswith("apply_patch:")
            and not b.startswith("apply_patch:")
            and all(tail[i] == (a if i % 2 == 0 else b) for i in range(window_len))
        ):
            return (
                f"LOOP_BREAKER_INTERVENTION: Detected {cycles}-cycle alternating oscillation "
                f"({a[:90]} <-> {b[:90]}). Break the loop now by synthesizing findings into a "
                "concrete apply_patch or run_verified_oracle call."
            )
    return ""


def detect_setup_or_import_error(error_text: str) -> tuple[str, str] | None:
    """Identify Python import/syntax/indentation setup failures in oracle stderr/stdout."""
    raw = str(error_text or "")
    if not raw.strip():
        return None
    for err_kind, pat in _SETUP_ERROR_PATTERNS:
        m = pat.search(raw)
        if m:
            return err_kind, m.group(0).strip()[:220]
    return None


@dataclass
class ProbeFirstBudgetGuard:
    """Enforces Probe-First deadline & ImportError/SyntaxError bonus-step auto-repair."""

    probe_deadline_step: int = 5
    max_setup_bonus_steps: int = 2
    valid_probes_completed: int = 0
    setup_errors_detected: int = 0
    bonus_steps_granted: int = 0
    deadline_nudged: bool = False
    has_patched: bool = False
    green_oracle_on_current_patch: bool = False
    premature_submit_blocks: int = 0

    def build_deadline_nudge(self, step: int) -> str:
        """Emit `PROBE_FIRST_DEADLINE` once if step reaches deadline with 0 probes/edits completed."""
        if (
            self.probe_deadline_step > 0
            and step >= self.probe_deadline_step
            and self.valid_probes_completed == 0
            and not self.has_patched
            and not self.deadline_nudged
        ):
            self.deadline_nudged = True
            return (
                f"[PROBE_FIRST_DEADLINE: Reached step {step} with 0 probes/edits completed. "
                "Stop pure file-reading exploration now — run `run_verified_oracle` as an executable "
                "baseline probe or apply your first targeted `apply_patch` immediately.]"
            )
        return ""

    def record_tool_outcome(self, tool_name: str, obs: Mapping[str, Any]) -> dict[str, Any]:
        """Track valid probes and grant bounded `+1` bonus step (cap `+2`) on import/syntax setup errors."""
        if tool_name == "apply_patch" and obs.get("ok"):
            self.has_patched = True
            self.green_oracle_on_current_patch = False
            return {"bonus_granted": 0, "setup_error": "", "repair_nudge": ""}

        if tool_name != "run_verified_oracle":
            return {"bonus_granted": 0, "setup_error": "", "repair_nudge": ""}

        if obs.get("passed"):
            self.valid_probes_completed += 1
            self.green_oracle_on_current_patch = True
            return {"bonus_granted": 0, "setup_error": "", "repair_nudge": ""}

        self.green_oracle_on_current_patch = False

        err_blob = f"{obs.get('stderr') or ''}\n{obs.get('stdout') or ''}"
        detected = detect_setup_or_import_error(err_blob)
        if detected is None:
            # Valid behavioral probe failure (e.g., AssertionError) counts as a completed probe
            self.valid_probes_completed += 1
            return {"bonus_granted": 0, "setup_error": "", "repair_nudge": ""}

        err_kind, detail = detected
        self.setup_errors_detected += 1
        bonus = 0
        if self.bonus_steps_granted < max(0, int(self.max_setup_bonus_steps)):
            self.bonus_steps_granted += 1
            bonus = 1
        nudge = (
            f"SETUP_ERROR_AUTO_REPAIR ({err_kind}): {detail}. "
            "This broken setup/import run was NOT counted as a completed probe"
            + (
                f" and +{bonus} bonus step was granted ({self.bonus_steps_granted}/{self.max_setup_bonus_steps} used)."
                if bonus
                else "."
            )
            + " Fix the import path, symbol name, or syntax typo first, then re-run run_verified_oracle."
        )
        return {"bonus_granted": bonus, "setup_error": err_kind, "repair_nudge": nudge}

    def should_block_premature_submit(
        self,
        *,
        has_green_oracle: bool | None = None,
        touched_files_count: int | None = None,
    ) -> str:
        """Hard code-level rejection for premature `submit_manifest` calls."""
        if self.valid_probes_completed == 0:
            self.premature_submit_blocks += 1
            return (
                "PROBE_REQUIRED_BEFORE_SUBMIT: Cannot finalize submit_manifest with 0 valid "
                "oracle probes completed. Execute run_verified_oracle first."
            )
        oracle_green = (
            self.green_oracle_on_current_patch
            if has_green_oracle is None
            else (bool(has_green_oracle) and self.green_oracle_on_current_patch)
        )
        if not oracle_green:
            self.premature_submit_blocks += 1
            return (
                "ORACLE_GREEN_REQUIRED_ON_CURRENT_PATCH: Cannot finalize submit_manifest without "
                "a passing run_verified_oracle on the current patch. Re-run run_verified_oracle first."
            )
        if touched_files_count is not None and int(touched_files_count) <= 0:
            self.premature_submit_blocks += 1
            return (
                "NO_MODIFIED_FILES_BEFORE_SUBMIT: Cannot finalize submit_manifest with 0 modified files."
            )
        return ""

    def summary(self) -> dict[str, Any]:
        return {
            "valid_probes_completed": self.valid_probes_completed,
            "setup_errors_detected": self.setup_errors_detected,
            "bonus_steps_granted": self.bonus_steps_granted,
            "deadline_nudged": self.deadline_nudged,
            "green_oracle_on_current_patch": self.green_oracle_on_current_patch,
            "premature_submit_blocks": self.premature_submit_blocks,
        }
