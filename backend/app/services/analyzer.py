"""
Static analysis engine for DIVERGE AI.

Every challenge, security score and maintainability score produced by the
platform must be traceable to something real. This module inspects submitted
Python source code with the AST and returns structured, evidence-backed
findings (code pattern + location + why it matters + demanded test).

It is used for:
  1. Challenge generation (Phase 2)  -> real weaknesses in real code.
  2. Security scoring                -> deny-list scan before sandbox execution.
  3. Maintainability scoring          -> objective code metrics.
  4. Hidden Risk Radar               -> aggregated unresolved risk per proposal.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional

# ---------------------------------------------------------------------------
# Policy: which stdlib imports are allowed to run inside the sandbox.
# Anything outside this list is blocked *before* execution (defence in depth:
# the subprocess isolation alone is not a security boundary).
# ---------------------------------------------------------------------------
ALLOWED_IMPORTS = {
    "collections", "heapq", "threading", "time", "math", "itertools",
    "functools", "typing", "dataclasses", "re", "bisect", "array", "enum",
    "abc", "copy", "operator", "string", "queue", "types", "warnings",
    "traceback", "contextlib", "statistics", "decimal",
    "fractions", "uuid", "hashlib", "hmac", "secrets", "base64", "textwrap",
    "json", "datetime", "random", "io", "calendar", "unicodedata",
}

DENIED_CALLS = {
    "eval": "dynamic code evaluation",
    "exec": "dynamic code execution",
    "compile": "dynamic code compilation",
    "__import__": "dynamic import",
    "open": "filesystem access",
    "input": "blocking stdin read",
    "breakpoint": "debugger attach",
}

DENIED_MODULES = {
    "os", "sys", "subprocess", "socket", "shutil", "pathlib", "importlib",
    "ctypes", "requests", "urllib", "http", "pickle", "marshal", "tempfile",
    "multiprocessing", "asyncio", "webbrowser", "signal", "pty", "fcntl",
    "resource", "platform", "glob", "fileinput", "sqlite3", "httpx", "aiohttp",
}

#: Dunder *attribute access* that is tolerated inside sandboxed code.
#: Anything else (``__class__``, ``__bases__``, ``__subclasses__``,
#: ``__globals__`` …) is the classic interpreter-escape surface and is
#: blocked before a single byte of the proposal executes.
SAFE_DUNDERS = {
    "__init__", "__name__", "__doc__", "__module__", "__qualname__",
    "__repr__", "__str__", "__eq__", "__ne__", "__hash__", "__len__",
    "__contains__", "__iter__", "__next__", "__enter__", "__exit__",
    "__new__", "__bool__",
}


@dataclass
class Finding:
    """A single evidence-backed weakness discovered in source code."""
    category: str          # Security | Performance | Edge Case | Logic | Scalability | Maintainability | Concurrency
    severity: str          # CRITICAL | MAJOR | MINOR
    issue: str             # short title
    evidence: str          # concrete code evidence (line / pattern)
    test_required: str     # the empirical test that would confirm/refute it
    line: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class _Visitor(ast.NodeVisitor):
    """Collects structural signals from the AST in one pass."""

    def __init__(self) -> None:
        self.imports: List[str] = []
        self.denied_calls: List[Dict[str, Any]] = []
        self.denied_dunders: List[Dict[str, Any]] = []
        self.nested_loops: List[int] = []
        self.remove_calls: List[int] = []
        self.minmax_calls: List[int] = []
        self.full_scans: List[Dict[str, Any]] = []
        self.loop_body_minmax: List[int] = []
        self.lock_present = False
        self.check_then_act: List[Dict[str, Any]] = []
        self.list_names: set = set()
        self.membership_tests: List[Dict[str, Any]] = []
        self._guard_depth = 0
        self.assert_count = 0
        self.raise_count = 0
        self.isinstance_count = 0
        self.bare_excepts: List[int] = []
        self.has_try = False
        self.funcs: List[Dict[str, Any]] = []
        self._loop_depth = 0
        self._func_stack: List[str] = []
        self._seen_checks: Dict[str, int] = {}

    # -- imports -----------------------------------------------------------
    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self.imports.append(alias.name.split(".")[0])
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.module:
            self.imports.append(node.module.split(".")[0])
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        """Block interpreter-escape dunder access (``__class__``,
        ``__bases__``, ``__subclasses__``, ``__globals__`` …)."""
        attr = node.attr
        if attr.startswith("__") and attr.endswith("__") and attr not in SAFE_DUNDERS:
            self.denied_dunders.append({"name": attr, "line": node.lineno})
        self.generic_visit(node)

    # -- calls -------------------------------------------------------------
    def visit_Call(self, node: ast.Call) -> None:
        name = self._call_name(node)
        if name in DENIED_CALLS:
            self.denied_calls.append({"name": name, "line": node.lineno})
        if name in ("threading.Lock", "threading.RLock", "Lock", "RLock"):
            self.lock_present = True
        if name in ("min", "max"):
            self.minmax_calls.append(node.lineno)
            if self._loop_depth > 0:
                self.loop_body_minmax.append(node.lineno)
            # min/max over a whole collection (not a literal or range) is an O(N) scan
            if node.args and isinstance(node.args[0], (ast.Name, ast.Attribute)):
                self.full_scans.append({"name": name, "line": node.lineno,
                                        "arg": self._dotted(node.args[0])})
        if name.endswith(".remove") or name == "remove":
            self.remove_calls.append(node.lineno)
        if name in ("assert",):
            self.assert_count += 1
        if name == "isinstance":
            self.isinstance_count += 1
        # Track list-like receivers: x.append(...), x.pop(...), x.remove(...)
        fn = node.func
        if isinstance(fn, ast.Attribute) and fn.attr in (
            "append", "pop", "insert", "extend", "remove", "sort", "clear"
        ):
            self.list_names.add(self._dotted(fn.value))
        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign) -> None:
        if isinstance(node.value, (ast.List, ast.ListComp)):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    self.list_names.add(t.id)
        self.generic_visit(node)

    def visit_Compare(self, node: ast.Compare) -> None:
        """Record `x in container` membership tests (container may be a list -> O(N))."""
        for op, comp in zip(node.ops, node.comparators):
            if isinstance(op, (ast.In, ast.NotIn)) and isinstance(node.left, ast.Name):
                container = self._dotted(comp)
                self.membership_tests.append({
                    "key": node.left.id,
                    "container": container,
                    "is_list": container in self.list_names,
                    "line": node.lineno,
                })
        self.generic_visit(node)

    # -- control flow ------------------------------------------------------
    def visit_For(self, node: ast.For) -> None:
        self._loop_depth += 1
        if self._loop_depth >= 2:
            self.nested_loops.append(node.lineno)
        self.generic_visit(node)
        self._loop_depth -= 1

    visit_While = visit_For

    def visit_Assert(self, node: ast.Assert) -> None:
        self.assert_count += 1
        self.generic_visit(node)

    def visit_Raise(self, node: ast.Raise) -> None:
        self.raise_count += 1
        self.generic_visit(node)

    def visit_Try(self, node: ast.Try) -> None:
        self.has_try = True
        for handler in node.handlers:
            if handler.type is None:
                self.bare_excepts.append(handler.lineno)
        self.generic_visit(node)

    def visit_With(self, node: ast.With) -> None:
        """Track `with some_lock:` critical sections so guarded checks are not flagged."""
        guarded = False
        for item in node.items:
            txt = self._dotted(item.context_expr).lower()
            if any(tag in txt for tag in ("lock", "mutex", "semaph", "guard")):
                guarded = True
        if guarded:
            self._guard_depth += 1
        self.generic_visit(node)
        if guarded:
            self._guard_depth -= 1

    def visit_If(self, node: ast.If) -> None:
        """Detect `if key in store:` guards (check) with later mutation (act)."""
        test = node.test
        container: Optional[str] = None
        if isinstance(test, ast.Compare) and isinstance(test.left, ast.Name):
            if len(test.ops) == 1 and isinstance(test.ops[0], (ast.In, ast.NotIn)):
                container = self._dotted(test.comparators[0])
        if container:
            self.check_then_act.append({
                "container": container,
                "line": node.lineno,
                "guarded": self._guard_depth > 0,
            })
            self._seen_checks[container] = node.lineno
        self.generic_visit(node)

    @staticmethod
    def _dotted(node: ast.AST) -> str:
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Call):
            # `with self._lock_for(tx_id):` — the lock lives on the callee.
            return _Visitor._dotted(node.func)
        if isinstance(node, ast.Attribute):
            parts = [node.attr]
            cur = node.value
            while isinstance(cur, ast.Attribute):
                parts.append(cur.attr)
                cur = cur.value
            if isinstance(cur, ast.Name):
                parts.append(cur.id)
            return ".".join(reversed(parts))
        if isinstance(node, ast.Subscript):
            return _Visitor._dotted(node.value)
        return ""

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._func_stack.append(node.name)
        self.funcs.append({
            "name": node.name,
            "line": node.lineno,
            "doc": ast.get_docstring(node) is not None,
            "has_annotations": any(
                a.annotation is not None for a in node.args.args
            ) and node.returns is not None,
            "args": [a.arg for a in node.args.args if a.arg not in ("self", "cls")],
        })
        self.generic_visit(node)
        self._func_stack.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    # -- helpers -----------------------------------------------------------
    @staticmethod
    def _call_name(node: ast.Call) -> str:
        fn = node.func
        if isinstance(fn, ast.Name):
            return fn.id
        if isinstance(fn, ast.Attribute):
            parts = [fn.attr]
            cur = fn.value
            while isinstance(cur, ast.Attribute):
                parts.append(cur.attr)
                cur = cur.value
            if isinstance(cur, ast.Name):
                parts.append(cur.id)
            return ".".join(reversed(parts))
        return ""


def _parse(code: str) -> Optional[ast.AST]:
    try:
        return ast.parse(code or "")
    except SyntaxError:
        return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def security_policy_scan(code: str) -> List[Dict[str, Any]]:
    """Return policy violations that must block sandbox execution."""
    tree = _parse(code)
    if tree is None:
        return []  # syntax errors are reported separately by the sandbox
    v = _Visitor()
    v.visit(tree)
    violations: List[Dict[str, Any]] = []
    for imp in sorted(set(v.imports)):
        if imp in DENIED_MODULES or (imp not in ALLOWED_IMPORTS and imp not in ("__future__",)):
            violations.append({
                "type": "DENIED_IMPORT",
                "module": imp,
                "reason": "module is outside the sandbox allow-list",
            })
    for call in v.denied_calls:
        violations.append({
            "type": "DENIED_CALL",
            "call": call["name"],
            "reason": DENIED_CALLS.get(call["name"], "blocked call"),
            "line": call.get("line"),
        })
    for dunder in v.denied_dunders:
        violations.append({
            "type": "DENIED_DUNDER",
            "call": dunder["name"],
            "reason": "dunder attribute access is blocked in the sandbox "
                      "(interpreter-escape surface)",
            "line": dunder.get("line"),
        })
    return violations


def analyze_code(code: str, concurrency_required: bool = False) -> List[Finding]:
    """Produce evidence-backed weaknesses found in `code`.

    `concurrency_required` must be set only when the problem's contract demands
    thread-safety — race findings are then checked against the actual code.
    """
    tree = _parse(code)
    if tree is None:
        return [Finding(
            category="Logic",
            severity="CRITICAL",
            issue="Source does not parse",
            evidence="ast.parse raised SyntaxError — the proposal cannot be executed at all.",
            test_required="Attempt compilation in the sandbox.",
        )]

    v = _Visitor()
    v.visit(tree)
    findings: List[Finding] = []

    # --- Security -------------------------------------------------------
    for viol in security_policy_scan(code):
        if viol["type"] == "DENIED_IMPORT":
            findings.append(Finding(
                category="Security", severity="MAJOR",
                issue=f"Blocked import of `{viol['module']}`",
                evidence=f"import {viol['module']} — {viol['reason']}.",
                test_required="Static security policy scan (no execution required).",
            ))
        else:
            findings.append(Finding(
                category="Security", severity="CRITICAL",
                issue=f"Blocked call to `{viol['call']}`",
                evidence=f"{viol['call']}() at line {viol.get('line')} — {viol['reason']}.",
                test_required="Static security policy scan (no execution required).",
            ))

    # --- Performance / scalability -------------------------------------
    for lineno in v.remove_calls:
        findings.append(Finding(
            category="Performance", severity="MAJOR",
            issue="Linear `list.remove()` on a hot path",
            evidence=f"list.remove() at line {lineno} performs an O(N) scan per call; "
                     "under sustained load total cost becomes O(N^2).",
            test_required="High-throughput stress test measuring wall-clock time.",
            line=lineno,
        ))
    for scan in v.full_scans:
        findings.append(Finding(
            category="Scalability", severity="MAJOR",
            issue=f"Full-collection `{scan['name']}()` scan in a hot path",
            evidence=f"{scan['name']}({scan['arg']}) at line {scan['line']} walks the entire "
                     "collection on every call — O(N) where O(1) is expected.",
            test_required="Scale input from 10 to 10,000 and compare latency growth.",
            line=scan["line"],
        ))
    if v.nested_loops:
        findings.append(Finding(
            category="Performance", severity="MAJOR",
            issue="Nested iteration (quadratic scan)",
            evidence=f"Nested loop starting at line {v.nested_loops[0]}; "
                     "pairwise scanning is O(N^2) in input size.",
            test_required="Quadratic growth benchmark with N = 1k, 5k, 10k.",
            line=v.nested_loops[0],
        ))
    for mt in v.membership_tests:
        if mt["container"] in v.list_names:
            findings.append(Finding(
                category="Performance", severity="MAJOR",
                issue="O(N) list membership scan on the duplicate-check path",
                evidence=f"`{mt['key']} in {mt['container']}` at line {mt['line']} walks a list "
                         "linearly; duplicate checks therefore grow with history (O(N^2) total).",
                test_required="Duplicate-volume stress test measuring latency growth with N submissions.",
                line=mt["line"],
            ))

    # --- Concurrency (only when the contract requires thread-safety) -----
    if concurrency_required:
        unguarded = [c for c in v.check_then_act if not c["guarded"]]
        if unguarded and not v.lock_present:
            c0 = unguarded[0]
            findings.append(Finding(
                category="Concurrency", severity="CRITICAL",
                issue="Check-then-act on shared state without a lock",
                evidence=f"Membership test on shared container `{c0['container']}` at line "
                         f"{c0['line']} is followed by mutation with no threading.Lock/RLock "
                         "anywhere in the module — a classic TOCTOU race under concurrent "
                         "requests.",
                test_required="Barrier-synchronised multi-threaded duplicate-submission test "
                              "asserting exactly one acceptance.",
                line=c0["line"],
            ))
        elif unguarded:
            c0 = unguarded[0]
            findings.append(Finding(
                category="Concurrency", severity="CRITICAL",
                issue="Unguarded read-modify-write window",
                evidence=f"Membership test on `{c0['container']}` at line {c0['line']} sits "
                         "outside every lock scope in the module — concurrent callers can both "
                         "observe 'absent' and both proceed.",
                test_required="Barrier-synchronised multi-threaded duplicate-submission test.",
                line=c0["line"],
            ))
        elif not v.lock_present and v.check_then_act:
            findings.append(Finding(
                category="Concurrency", severity="MAJOR",
                issue="No synchronisation primitive for shared state",
                evidence="Shared-state membership tests exist but the module never creates a "
                         "lock; correctness under threads is unproven.",
                test_required="Multi-threaded duplicate-submission test.",
            ))

    # --- Edge cases / validation ---------------------------------------
    if v.assert_count == 0 and v.raise_count == 0 and v.isinstance_count == 0:
        findings.append(Finding(
            category="Edge Case", severity="MAJOR",
            issue="No input validation or contract enforcement",
            evidence="No assert/raise/isinstance anywhere in the module — invalid "
                     "inputs propagate silently or crash with unhandled exceptions.",
            test_required="Hostile-input test passing invalid types and boundary values.",
        ))
    elif v.assert_count > 0:
        findings.append(Finding(
            category="Edge Case", severity="MINOR",
            issue="Assertions are stripped under `python -O`",
            evidence=f"{v.assert_count} assert statement(s) used for contract enforcement; "
                     "optimised bytecode removes them entirely.",
            test_required="Run contract tests under `python -O`.",
        ))

    # --- Reliability ----------------------------------------------------
    for lineno in v.bare_excepts:
        findings.append(Finding(
            category="Reliability", severity="MAJOR",
            issue="Bare `except:` swallows all errors",
            evidence=f"except clause at line {lineno} catches BaseException, hiding "
                     "real failures from the test harness.",
            test_required="Fault-injection test asserting errors surface as ERROR.",
            line=lineno,
        ))

    # --- Maintainability -------------------------------------------------
    lines = [ln for ln in (code or "").splitlines() if ln.strip()]
    if len(lines) > 140:
        findings.append(Finding(
            category="Maintainability", severity="MINOR",
            issue="Oversized single unit",
            evidence=f"{len(lines)} non-blank lines in one module exceeds the 140-line "
                     "review budget.",
            test_required="Static maintainability metric.",
        ))

    return findings


def code_metrics(code: str) -> Dict[str, Any]:
    """Objective maintainability metrics (all derived from the source)."""
    src = code or ""
    tree = _parse(src)
    lines = [ln for ln in src.splitlines() if ln.strip()]
    metrics: Dict[str, Any] = {
        "parseable": tree is not None,
        "lines": len(lines),
        "functions": 0,
        "documented_functions": 0,
        "annotated_functions": 0,
        "comment_lines": sum(1 for ln in lines if ln.strip().startswith("#")),
        "assert_count": 0,
        "bare_except_count": 0,
        "max_nesting": 0,
    }
    if tree is None:
        return metrics

    v = _Visitor()
    v.visit(tree)
    metrics["functions"] = len(v.funcs)
    metrics["documented_functions"] = sum(1 for f in v.funcs if f["doc"])
    metrics["annotated_functions"] = sum(1 for f in v.funcs if f["has_annotations"])
    metrics["assert_count"] = v.assert_count
    metrics["bare_except_count"] = len(v.bare_excepts)

    def depth(node: ast.AST, d: int = 0) -> int:
        best = d
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.For, ast.While, ast.If, ast.With, ast.Try)):
                best = max(best, depth(child, d + 1))
            else:
                best = max(best, depth(child, d))
        return best

    metrics["max_nesting"] = depth(tree)
    return metrics


def maintainability_score(metrics: Dict[str, Any]) -> float:
    """Map objective metrics to a 0-100 score. No agent identity involved."""
    if not metrics.get("parseable", False):
        return 0.0
    score = 100.0
    fns = metrics.get("functions", 0) or 0
    if fns:
        doc_ratio = metrics["documented_functions"] / fns
        ann_ratio = metrics["annotated_functions"] / fns
        score -= (1.0 - doc_ratio) * 18.0
        score -= (1.0 - ann_ratio) * 12.0
    else:
        score -= 15.0
    if metrics["lines"] > 140:
        score -= 12.0
    if metrics["lines"] > 300:
        score -= 10.0
    score -= min(20.0, metrics["bare_except_count"] * 8.0)
    if metrics["max_nesting"] > 4:
        score -= (metrics["max_nesting"] - 4) * 5.0
    if metrics["comment_lines"] == 0 and metrics["lines"] > 30:
        score -= 6.0
    return round(max(0.0, min(100.0, score)), 1)


def security_score(findings: List[Finding], executed_security_tests_passed: Optional[float] = None) -> float:
    """Security score from static findings + hostile-input test outcomes."""
    score = 95.0
    for f in findings:
        if f.category == "Security":
            score -= 30.0 if f.severity == "CRITICAL" else 15.0
        elif f.category == "Concurrency" and f.severity == "CRITICAL":
            score -= 12.0
    if executed_security_tests_passed is not None:
        score = score * 0.6 + (executed_security_tests_passed * 100.0) * 0.4
    return round(max(0.0, min(100.0, score)), 1)


def hidden_risk_radar(findings: List[Finding], unresolved_challenges: int) -> Dict[str, Any]:
    """Aggregate residual risk by category for the Hidden Risk Radar panel."""
    buckets: Dict[str, Dict[str, int]] = {}
    for f in findings:
        b = buckets.setdefault(f.category, {"CRITICAL": 0, "MAJOR": 0, "MINOR": 0})
        b[f.severity] = b.get(f.severity, 0) + 1
    total_critical = sum(b.get("CRITICAL", 0) for b in buckets.values()) + (
        unresolved_challenges if unresolved_challenges > 0 else 0
    )
    return {
        "by_category": buckets,
        "unresolved_challenges": unresolved_challenges,
        "critical_risk_count": total_critical,
        "risk_level": "HIGH" if total_critical >= 3 else ("MEDIUM" if total_critical >= 1 else "LOW"),
    }
