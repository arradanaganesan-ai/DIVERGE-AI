"""Static analysis + isolated sandbox security invariants.

The analyzer must detect real performance/concurrency smells in *actual*
proposal source (and must not false-positive on lock-guarded code), and
the sandbox must never execute dangerous payloads or fabricate results.
"""
from app.services.analyzer import analyze_code, hidden_risk_radar, security_policy_scan
from app.services.sandbox import sandbox

NESTED_LOOPS = """
def solve(nums, target):
    for i in range(len(nums)):
        for j in range(i + 1, len(nums)):
            if nums[i] + nums[j] == target:
                return [i, j]
    return []
"""

LIST_MEMBERSHIP = """
class API:
    def __init__(self):
        self.seen = []
    def submit(self, tx):
        if tx in self.seen:
            return "DUPLICATE"
        self.seen.append(tx)
        return "ACCEPTED"
"""

FULL_SCAN = """
def worst(items):
    return min(items, key=lambda x: x)
"""

GUARDED_LOCK = """
import threading
class API:
    def __init__(self):
        self._lock = threading.Lock()
        self._seen = set()
    def submit(self, tx):
        with self._lock:
            if tx in self._seen:
                return "DUPLICATE"
            self._seen.add(tx)
        return "ACCEPTED"
"""

UNGUARDED_RACE = """
class API:
    def __init__(self):
        self._seen = set()
    def submit(self, tx):
        if tx in self._seen:
            return "DUPLICATE"
        self._seen.add(tx)
        return "ACCEPTED"
"""


def test_detects_nested_quadratic_loops():
    findings = analyze_code(NESTED_LOOPS, concurrency_required=False)
    assert any(f.category in ("Performance", "Scalability")
               for f in findings), [f.category for f in findings]


def test_detects_list_membership_scan():
    findings = analyze_code(LIST_MEMBERSHIP, concurrency_required=False)
    perf = [f for f in findings if f.category == "Performance"]
    assert perf, [f.category for f in findings]
    assert perf[0].severity in ("MAJOR", "CRITICAL")
    assert "test" in perf[0].test_required.lower() or \
        "probe" in perf[0].test_required.lower()


def test_detects_full_collection_scan():
    findings = analyze_code(FULL_SCAN, concurrency_required=False)
    assert findings, "min() over the whole collection must be flagged"


def test_lock_guarded_code_is_not_flagged_for_concurrency():
    findings = analyze_code(GUARDED_LOCK, concurrency_required=True)
    assert not [f for f in findings if f.category == "Concurrency"], \
        [f.issue for f in findings]


def test_unguarded_check_then_act_is_flagged_critical():
    findings = analyze_code(UNGUARDED_RACE, concurrency_required=True)
    conc = [f for f in findings if f.category == "Concurrency"]
    assert conc, "unguarded check-then-act must be flagged"
    assert conc[0].severity == "CRITICAL"
    assert "thread" in conc[0].test_required.lower()


def test_security_policy_blocks_denied_imports():
    hits = security_policy_scan("import os\nos.remove('x')")
    assert hits, "denied module import must be caught by the static scan"
    hits2 = security_policy_scan("open('/etc/passwd').read()")
    assert hits2, "denied builtin must be caught"


def test_hidden_risk_radar_scales_with_findings():
    empty = analyze_code("def f():\n    return 1\n", concurrency_required=False)
    radar_empty = hidden_risk_radar(empty, 0)
    radar_busy = hidden_risk_radar(
        analyze_code(UNGUARDED_RACE, concurrency_required=True) +
        analyze_code(LIST_MEMBERSHIP, concurrency_required=False), 3)
    assert radar_busy["critical_risk_count"] >= radar_empty["critical_risk_count"]
    assert radar_busy["risk_level"] != "LOW" or radar_empty["risk_level"] == "LOW"


# ---------------------------------------------------------------------------
# sandbox security
# ---------------------------------------------------------------------------

def test_denied_import_never_executes():
    code = "import os\nprint('SIDE_EFFECT')\n"
    result = sandbox.execute_python_code(
        code, "print('RAN')", "RAN")
    assert result["status"] == "ERROR"
    assert "SECURITY_BLOCKED" in (result.get("error_message") or "")
    # the payload never produced output
    assert result.get("actual_output") in (None, "")


def test_denied_dunder_access_blocked():
    code = "x = ().__class__.__bases__[0].__subclasses__()\n"
    result = sandbox.execute_python_code(code, "print('RAN')", "RAN")
    assert result["status"] == "ERROR"
    assert "SECURITY_BLOCKED" in (result.get("error_message") or "")


def test_syntax_error_reports_error_not_pass():
    result = sandbox.execute_python_code(
        "def broken(:\n    pass\n", "print('RAN')", "RAN")
    assert result["status"] == "ERROR"
    assert result["actual_output"] in (None, "")


def test_runtime_crash_reports_error():
    result = sandbox.execute_python_code(
        "def solve():\n    raise ValueError('boom')\n",
        "solve()", "ignored")
    assert result["status"] == "ERROR"


def test_json_array_expected_outputs_match_any_order():
    code = "def solve():\n    return 'OK'\n"
    result = sandbox.execute_python_code(
        code, "print(solve())", '["OK", "PASSED"]')
    assert result["status"] == "PASSED"
    # and a non-matching value still fails honestly
    miss = sandbox.execute_python_code(code, "print(solve())", '["FAIL"]')
    assert miss["status"] == "FAILED"


def test_python_flags_allow_only_optimise():
    # -O is honoured: the assert below is stripped, so the probe runs
    code = "def solve():\n    assert False, 'stripped under -O'\n    return 'ok'\n"
    with_o = sandbox.execute_python_code(
        code, "print(solve())", "ok", python_flags=["-O"])
    assert with_o["status"] == "PASSED"
    # without -O the assert fires -> ERROR
    without = sandbox.execute_python_code(code, "print(solve())", "ok")
    assert without["status"] == "ERROR"
    # dangerous flags are silently dropped (allow-list)
    sneaky = sandbox.execute_python_code(
        "print('x')", "print('x')", "x",
        python_flags=["-c", "import os", "--something"])
    assert sneaky["status"] == "PASSED"  # -c never passed through


def test_timeout_is_failed_with_reason():
    result = sandbox.execute_python_code(
        "def solve():\n    import time\n    time.sleep(30)\n",
        "solve()", "never", timeout_seconds=1.0)
    assert result["status"] == "FAILED"
    assert "timed out" in (result.get("error_message") or "")
