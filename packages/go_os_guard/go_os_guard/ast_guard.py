"""Zero-Token Deterministic Python AST CI Invariant Checker (`GO-AST-000..010`).

Hardened with fail-closed syntax checks, tuple-exception inspection, urllib/requests/httpx
redirect-auth tracking, repo-relative line-ceiling ratchets, symlink anti-escape,
and mandatory justification text on inline `# noqa: GO-AST-NNN <reason>` suppressions.

Zero third-party dependencies (pure Python stdlib `ast`), zero LLM tokens, 0% prompt drift:
  - GO-AST-000 (CRITICAL): Python SyntaxError (fail-closed, never silently skipped).
  - GO-AST-001 (HIGH): Broad `except:` / `except Exception:` / tuple containing Exception
    silently swallowing errors via `pass` / `...`.
  - GO-AST-002 (HIGH): `subprocess.run/call/check_call/check_output` or HTTP call missing `timeout=`.
  - GO-AST-003 (HIGH): Mutable default argument (`[]`, `{}`, `set()`).
  - GO-AST-004 (HIGH): Guarded `if x not in sys.path: sys.path.insert(0, x)` precedence bug in reused workers.
  - GO-AST-005 (CRITICAL): `subprocess.*(..., shell=True)` with dynamic command string.
  - GO-AST-006 (CRITICAL): Security/verification/guard function returning literal `True` inside `except`.
  - GO-AST-007 (CRITICAL): Authenticated HTTP call (`requests`/`httpx` or `urllib.request.urlopen`
    with `Authorization`/`x-api-key`) without disabling cross-origin redirects.
  - GO-AST-008 (HIGH): `mock.patch` / `patch.object` missing `autospec=True` / `spec=` / `spec_set=`.
  - GO-AST-009 (HIGH): Budget/cap/rate/threshold validator calling raw `float(...)` without
    both `bool` rejection and `math.isfinite(...)` check.
  - GO-AST-010 (HIGH): Naive `json.dumps(...)[:N]` slicing corrupting JSON structure.
"""
from __future__ import annotations

import ast
from dataclasses import asdict, dataclass
from pathlib import Path
import re
from typing import Iterable, Sequence

NOQA_RE = re.compile(r"#\s*noqa:\s*([A-Z0-9_,\-]+)(.*)$", re.I)
RULE_ID_RE = re.compile(r"^GO-AST-\d{3}$")
NETWORK_METHODS = frozenset({"get", "post", "put", "patch", "delete", "head", "request", "urlopen"})
SUBPROC_FUNCS = frozenset({"run", "call", "check_call", "check_output"})
SECURITY_FN_RE = re.compile(r"(verify|validate|check|audit|guard|allow|permit|auth|gate|admit|is_safe)", re.I)
CAP_FN_RE = re.compile(r"(budget|limit|cap|rate|threshold|quota|cost|price|usd|validate_amount)", re.I)
AUTH_HEADER_RE = re.compile(r"(authorization|x-api-key|api-key|bearer)", re.I)
SKIP_DIRS = frozenset({".git", ".venv", "venv", "__pycache__", "node_modules", ".state"})


@dataclass(frozen=True)
class AstFinding:
    rule_id: str
    severity: str
    file: str
    line: int
    message: str
    remediation: str


def _suppressed_rules(source_lines: Sequence[str], lineno: int) -> set[str]:
    """Allow `# noqa: GO-AST-NNN <mandatory reason (>=6 chars)>` inline suppression only."""
    if 1 <= lineno <= len(source_lines):
        m = NOQA_RE.search(source_lines[lineno - 1])
        if m:
            rule_tokens = [tok.strip().upper() for tok in m.group(1).split(",") if tok.strip()]
            reason = re.sub(r"^[\s:\-–—]+", "", m.group(2) or "").strip()
            if len(reason) >= 6:
                return {tok for tok in rule_tokens if RULE_ID_RE.match(tok)}
    return set()


def _dotted_name(node: ast.AST) -> str:
    parts: list[str] = []
    cur = node
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
    return ".".join(reversed(parts))


def _is_empty_or_pass(body: Sequence[ast.stmt]) -> bool:
    if not body:
        return True
    for st in body:
        if isinstance(st, ast.Pass):
            continue
        if isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant) and st.value.value is Ellipsis:
            continue
        return False
    return True


def _is_broad_exception(exc_type: ast.expr | None) -> bool:
    if exc_type is None:
        return True
    if isinstance(exc_type, ast.Name) and exc_type.id in ("Exception", "BaseException"):
        return True
    if isinstance(exc_type, ast.Tuple):
        return any(_is_broad_exception(elt) for elt in exc_type.elts)
    return False


def _fn_has_bool_runtime_guard(fn_node: ast.AST) -> bool:
    """True only when runtime code checks `isinstance(..., bool)` or `type(...) is/== bool`."""
    for sub in ast.walk(fn_node):
        if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == "isinstance" and len(sub.args) >= 2:
            typ_arg = sub.args[1]
            if isinstance(typ_arg, ast.Name) and typ_arg.id == "bool":
                return True
            if isinstance(typ_arg, ast.Tuple) and any(isinstance(e, ast.Name) and e.id == "bool" for e in typ_arg.elts):
                return True
        if isinstance(sub, ast.Compare) and isinstance(sub.left, ast.Call):
            if isinstance(sub.left.func, ast.Name) and sub.left.func.id == "type":
                if any(isinstance(c, ast.Name) and c.id == "bool" for c in sub.comparators):
                    return True
    return False


def _fn_has_isfinite_call(fn_node: ast.AST) -> bool:
    """True only when runtime code invokes `isfinite(...)` / `math.isfinite(...)`."""
    for sub in ast.walk(fn_node):
        if isinstance(sub, ast.Call):
            d = _dotted_name(sub.func)
            if d == "isfinite" or d.endswith(".isfinite"):
                return True
    return False


def _iter_handler_statements(stmts: Sequence[ast.stmt]) -> Iterable[ast.stmt]:
    """Walk statements inside an ExceptHandler without descending into nested functions/classes."""
    for st in stmts:
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        yield st
        for field_name in ("body", "orelse", "finalbody"):
            child_list = getattr(st, field_name, None)
            if isinstance(child_list, list):
                yield from _iter_handler_statements(child_list)
        if isinstance(st, ast.Try):
            for h in st.handlers:
                yield from _iter_handler_statements(h.body)
        elif hasattr(ast, "Match") and isinstance(st, ast.Match):
            for case in st.cases:
                yield from _iter_handler_statements(case.body)


def scan_source(
    source: str,
    filename: str = "<memory>",
    *,
    disabled_rules: Sequence[str] = (),
) -> list[AstFinding]:
    """Scan Python source code against GO-AST-000..010 invariants (fail-closed on SyntaxError)."""
    disabled = {str(r).strip().upper() for r in disabled_rules}
    try:
        tree = ast.parse(source, filename=filename)
    except SyntaxError as exc:
        if "GO-AST-000" in disabled:
            return []
        return [
            AstFinding(
                rule_id="GO-AST-000",
                severity="CRITICAL",
                file=filename,
                line=int(exc.lineno or 1),
                message=f"SyntaxError prevents AST verification: {exc.msg}",
                remediation="Fix the syntax error so deterministic AST invariant gates can verify this module.",
            )
        ]

    lines = source.splitlines()
    findings: list[AstFinding] = []

    def add(rule_id: str, severity: str, lineno: int, message: str, remediation: str) -> None:
        if rule_id in disabled or rule_id in _suppressed_rules(lines, lineno):
            return
        findings.append(AstFinding(rule_id, severity, filename, lineno, message, remediation))

    class _Visitor(ast.NodeVisitor):
        def __init__(self) -> None:
            self.fn_stack: list[str] = []
            self.fn_has_auth_request_stack: list[bool] = []
            self.fn_has_custom_opener_stack: list[bool] = []
            self.auth_vars_stack: list[set[str]] = [set()]

        def _all_auth_vars(self) -> set[str]:
            out: set[str] = set()
            for scope in self.auth_vars_stack:
                out.update(scope)
            return out

        def _record_auth_var_from_assign(self, targets: Sequence[ast.expr], value: ast.expr | None) -> None:
            if value is None:
                return
            try:
                val_src = ast.unparse(value)
            except Exception:
                return
            val_has_auth = bool(AUTH_HEADER_RE.search(val_src))
            for tgt in targets:
                if isinstance(tgt, ast.Name):
                    if val_has_auth:
                        self.auth_vars_stack[-1].add(tgt.id)
                    else:
                        self.auth_vars_stack[-1].discard(tgt.id)
                elif isinstance(tgt, ast.Subscript) and isinstance(tgt.value, ast.Name):
                    try:
                        key_src = ast.unparse(tgt.slice)
                    except Exception:
                        key_src = ""
                    if AUTH_HEADER_RE.search(key_src) or val_has_auth:
                        self.auth_vars_stack[-1].add(tgt.value.id)

        def visit_Assign(self, node: ast.Assign) -> None:
            self._record_auth_var_from_assign(node.targets, node.value)
            self.generic_visit(node)

        def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
            self._record_auth_var_from_assign([node.target], node.value)
            self.generic_visit(node)

        def _check_func(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
            # GO-AST-003: Mutable default args
            all_defaults = list(node.args.defaults) + [d for d in node.args.kw_defaults if d is not None]
            for d in all_defaults:
                is_mut = isinstance(d, (ast.List, ast.Dict, ast.Set)) or (
                    isinstance(d, ast.Call) and isinstance(d.func, ast.Name) and d.func.id in ("list", "dict", "set")
                )
                if is_mut:
                    add(
                        "GO-AST-003",
                        "HIGH",
                        d.lineno,
                        f"Function `{node.name}` uses a mutable default argument.",
                        "Default to `None` and initialize a fresh list/dict/set inside the function body.",
                    )

            fn_src = ast.unparse(node)
            # GO-AST-009: Permissive float() inside cap/budget/rate validator (AST-verified)
            if CAP_FN_RE.search(node.name):
                has_bool_guard = _fn_has_bool_runtime_guard(node)
                has_finite_guard = _fn_has_isfinite_call(node)
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == "float":
                        if not (has_bool_guard and has_finite_guard):
                            add(
                                "GO-AST-009",
                                "HIGH",
                                sub.lineno,
                                f"Budget/cap function `{node.name}` calls raw `float(...)` without both `bool` rejection and `math.isfinite` guard.",
                                "Reject `isinstance(v, bool)` and enforce `math.isfinite(val)` before trusting numeric caps/thresholds.",
                            )

            has_auth_req = bool("Request(" in fn_src and AUTH_HEADER_RE.search(fn_src))
            has_custom_opener = bool("build_opener" in fn_src or "HTTPRedirectHandler" in fn_src)
            self.fn_stack.append(node.name)
            self.fn_has_auth_request_stack.append(has_auth_req)
            self.fn_has_custom_opener_stack.append(has_custom_opener)
            self.auth_vars_stack.append(set())
            self.generic_visit(node)
            self.auth_vars_stack.pop()
            self.fn_stack.pop()
            self.fn_has_auth_request_stack.pop()
            self.fn_has_custom_opener_stack.pop()

        visit_FunctionDef = _check_func
        visit_AsyncFunctionDef = _check_func

        def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
            # GO-AST-001: Silent broad except: pass
            if _is_broad_exception(node.type) and _is_empty_or_pass(node.body):
                add(
                    "GO-AST-001",
                    "HIGH",
                    node.lineno,
                    "Broad `except` handler silently swallows errors with `pass`/`...`.",
                    "Catch a specific exception, record structured telemetry/error state, or re-raise (or justify explicitly).",
                )
            # GO-AST-006: Fail-open return True anywhere inside security/verification exception handler
            if self.fn_stack and SECURITY_FN_RE.search(self.fn_stack[-1]):
                for st in _iter_handler_statements(node.body):
                    if isinstance(st, ast.Return) and isinstance(st.value, ast.Constant) and st.value.value is True:
                        add(
                            "GO-AST-006",
                            "CRITICAL",
                            st.lineno,
                            f"Security/gate function `{self.fn_stack[-1]}` fails open (`return True`) in exception handler.",
                            "Fail closed (`return False` or raise) on unexpected errors inside verification/guard functions.",
                        )
            self.generic_visit(node)

        def visit_Call(self, node: ast.Call) -> None:
            dname = _dotted_name(node.func)
            kw_names = {kw.arg for kw in node.keywords if kw.arg is not None}
            has_kwargs_unpack = any(kw.arg is None for kw in node.keywords)

            if dname.startswith("subprocess.") and dname.split(".")[-1] in SUBPROC_FUNCS:
                # GO-AST-002: Missing timeout on subprocess calls
                if "timeout" not in kw_names and not has_kwargs_unpack:
                    add(
                        "GO-AST-002",
                        "HIGH",
                        node.lineno,
                        f"`{dname}(...)` called without an explicit `timeout=` bound.",
                        "Always pass `timeout=<seconds>` to prevent indefinite hung workers/daemons.",
                    )
                # GO-AST-005: shell=True with dynamic command (positional or keyword `args=`)
                for kw in node.keywords:
                    if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                        cmd_arg = (
                            node.args[0]
                            if node.args
                            else next((k.value for k in node.keywords if k.arg == "args"), None)
                        )
                        if cmd_arg is not None and not isinstance(cmd_arg, ast.Constant):
                            add(
                                "GO-AST-005",
                                "CRITICAL",
                                node.lineno,
                                f"`{dname}(..., shell=True)` invoked with a dynamic command.",
                                "Pass an argv list with `shell=False` to eliminate shell injection.",
                            )
            elif (
                dname in ("urllib.request.urlopen", "urlrequest.urlopen", "urlopen")
                or (dname.startswith(("requests.", "httpx.")) and dname.split(".")[-1] in NETWORK_METHODS)
            ):
                if "timeout" not in kw_names and not has_kwargs_unpack:
                    add(
                        "GO-AST-002",
                        "HIGH",
                        node.lineno,
                        f"Network call `{dname}(...)` missing explicit `timeout=`.",
                        "Always pass `timeout=<seconds>` so stalled upstreams fail fast and release worker slots.",
                    )
                # GO-AST-007: Auth headers (inline or intra-scope variable) without disabling redirects
                if dname.startswith(("requests.", "httpx.")):
                    call_src = ast.unparse(node)
                    has_auth = bool(AUTH_HEADER_RE.search(call_src))
                    if not has_auth:
                        auth_vars = self._all_auth_vars()
                        hdr_kw = next((kw.value for kw in node.keywords if kw.arg == "headers"), None)
                        if hdr_kw is not None and auth_vars:
                            has_auth = any(
                                isinstance(sub, ast.Name) and sub.id in auth_vars
                                for sub in ast.walk(hdr_kw)
                            )
                    if has_auth:
                        disables_redir = any(
                            kw.arg in ("allow_redirects", "follow_redirects")
                            and isinstance(kw.value, ast.Constant)
                            and kw.value.value is False
                            for kw in node.keywords
                        )
                        if not disables_redir:
                            add(
                                "GO-AST-007",
                                "CRITICAL",
                                node.lineno,
                                f"Authenticated `{dname}(...)` call does not disable redirects (credential leak risk).",
                                "Pass `allow_redirects=False` (`requests`) or `follow_redirects=False` (`httpx`) when sending credentials.",
                            )
                elif dname in ("urllib.request.urlopen", "urlrequest.urlopen", "urlopen"):
                    auth_vars = self._all_auth_vars()
                    arg_has_auth_var = bool(
                        auth_vars
                        and any(
                            isinstance(sub, ast.Name) and sub.id in auth_vars
                            for a in node.args[:1]
                            for sub in ast.walk(a)
                        )
                    )
                    in_auth_fn = bool(
                        (self.fn_has_auth_request_stack and self.fn_has_auth_request_stack[-1])
                        or arg_has_auth_var
                    )
                    has_opener = bool(self.fn_has_custom_opener_stack and self.fn_has_custom_opener_stack[-1])
                    if in_auth_fn and not has_opener:
                        add(
                            "GO-AST-007",
                            "CRITICAL",
                            node.lineno,
                            "Authenticated `urlopen(...)` follows HTTP 3xx redirects by default without a redirect-blocking opener.",
                            "Use `urllib.request.build_opener(NoRedirectHandler)` or strip credentials on cross-origin redirects.",
                        )
            elif dname in ("mock.patch", "mock.patch.object", "unittest.mock.patch", "unittest.mock.patch.object", "patch", "patch.object"):
                # GO-AST-008: Mock patch without autospec/spec
                if not any(k in kw_names for k in ("autospec", "spec", "spec_set")) and not has_kwargs_unpack:
                    add(
                        "GO-AST-008",
                        "HIGH",
                        node.lineno,
                        f"`{dname}(...)` called without `autospec=True`/`spec=` (mock-vs-real signature drift).",
                        "Pass `autospec=True` so CI catches renamed or nonexistent target methods.",
                    )
            self.generic_visit(node)

        def visit_Subscript(self, node: ast.Subscript) -> None:
            # GO-AST-010: Naive string slicing of json.dumps(...)[:N]
            if isinstance(node.slice, ast.Slice) and isinstance(node.value, ast.Call):
                if _dotted_name(node.value.func) == "json.dumps":
                    add(
                        "GO-AST-010",
                        "HIGH",
                        node.lineno,
                        "Naive slice on `json.dumps(...)[:N]` breaks JSON structure and silently drops trailing primary fields.",
                        "Prune secondary diagnostic lists/fields structurally BEFORE calling `json.dumps(...)`.",
                    )
            self.generic_visit(node)

        def visit_If(self, node: ast.If) -> None:
            # GO-AST-004: `if x not in sys.path: sys.path.insert(0, x)` precedence leak
            if isinstance(node.test, ast.Compare) and len(node.test.ops) == 1 and isinstance(node.test.ops[0], ast.NotIn):
                comp = node.test.comparators[0]
                if _dotted_name(comp) == "sys.path":
                    for st in node.body:
                        if isinstance(st, ast.Expr) and isinstance(st.value, ast.Call):
                            if _dotted_name(st.value.func) == "sys.path.insert":
                                add(
                                    "GO-AST-004",
                                    "HIGH",
                                    node.lineno,
                                    "Guarded `if x not in sys.path: sys.path.insert(0, x)` fails to move `x` to index 0 in reused worker processes.",
                                    "Unconditionally deduplicate and prepend (`sys.path = [p for p in sys.path if p != x]; sys.path.insert(0, x)`).",
                                )
            self.generic_visit(node)

    _Visitor().visit(tree)
    return findings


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


def scan_repository_ast(
    paths: Iterable[Path],
    *,
    disabled_rules: Sequence[str] = (),
    max_file_lines: int = 0,
    ratcheted_line_caps: dict[str, int] | None = None,
) -> dict[str, object]:
    """Scan Python files/directories and optionally enforce a non-test module line ceiling (repo-relative ratchets)."""
    findings: list[AstFinding] = []
    scanned_files = 0
    ratchets = {
        str(k).strip().replace("\\", "/").lstrip("./"): int(v)
        for k, v in (ratcheted_line_caps or {}).items()
        if str(k).strip()
    }
    for raw_p in paths:
        p = Path(raw_p).expanduser().resolve()
        targets: list[tuple[Path, str]] = []
        if not p.exists():
            findings.append(
                AstFinding(
                    rule_id="GO-AST-TARGET-MISSING",
                    severity="CRITICAL",
                    file=str(p),
                    line=1,
                    message=f"Requested AST scan target does not exist: {raw_p}",
                    remediation="Pass an existing Python file or repository directory; fail closed on typos.",
                )
            )
            continue
        if p.is_file() and p.suffix == ".py":
            targets.append((p, p.name))
        elif p.is_dir():
            for fp in sorted(p.rglob("*.py")):
                if any(part in SKIP_DIRS for part in fp.parts):
                    continue
                if fp.is_symlink() or not _is_confined_no_symlink(p, fp):
                    continue
                targets.append((fp, fp.relative_to(p).as_posix()))
        for fp, rel_posix in targets:
            scanned_files += 1
            src = fp.read_text(encoding="utf-8", errors="replace")
            findings.extend(scan_source(src, str(fp), disabled_rules=disabled_rules))
            if max_file_lines > 0 and "tests" not in Path(rel_posix).parts:
                line_count = len(src.splitlines())
                cap = ratchets.get(rel_posix, max_file_lines)
                if line_count > cap:
                    findings.append(
                        AstFinding(
                            rule_id="GO-AST-LINE-CAP",
                            severity="HIGH",
                            file=str(fp),
                            line=line_count,
                            message=f"Module `{rel_posix}` has {line_count} lines, exceeding ceiling {cap}.",
                            remediation="Decompose into focused single-responsibility modules.",
                        )
                    )
    if scanned_files == 0 and not any(f.rule_id == "GO-AST-TARGET-MISSING" for f in findings):
        findings.append(
            AstFinding(
                rule_id="GO-AST-NO-FILES-SCANNED",
                severity="HIGH",
                file="<empty>",
                line=1,
                message="Zero Python files were scanned.",
                remediation="Point `check-ast` at a directory containing Python source files.",
            )
        )
    return {
        "clean": len(findings) == 0,
        "scanned_files": scanned_files,
        "finding_count": len(findings),
        "findings": [asdict(f) for f in findings],
    }
