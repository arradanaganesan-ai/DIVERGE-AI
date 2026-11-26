"""Two Sum challenge pack (preserves the original five distinct implementations)."""
from __future__ import annotations

from typing import List

from app.services.packs.base import ChallengePack, PackProposal, PackTest, register

_ARCH_CODE = '''
def solve(nums, target):
    """Modular lookup approach with defensive boundary checking."""
    if not isinstance(nums, list) or not isinstance(target, (int, float)):
        return []
    lookup = {}
    for i, num in enumerate(nums):
        complement = target - num
        if complement in lookup:
            return [lookup[complement], i]
        lookup[num] = i
    return []
'''

_OPT_CODE = '''
def solve(nums, target):
    """Single-pass hash table with early termination."""
    seen = {}
    for i, x in enumerate(nums):
        needed = target - x
        if needed in seen:
            return [seen[needed], i]
        seen[x] = i
    return []
'''

_CRIT_CODE = '''
def solve(nums, target):
    """Pairwise scan: deliberately exposes quadratic behaviour for benchmarking."""
    for i in range(len(nums)):
        for j in range(i + 1, len(nums)):
            if nums[i] + nums[j] == target:
                return [i, j]
    return []
'''

_INNO_CODE = '''
def solve(nums, target):
    """Two-pointer over a value-sorted index journal."""
    indexed = sorted(enumerate(nums), key=lambda x: x[1])
    l, r = 0, len(indexed) - 1
    while l < r:
        s = indexed[l][1] + indexed[r][1]
        if s == target:
            return sorted([indexed[l][0], indexed[r][0]])
        elif s < target:
            l += 1
        else:
            r -= 1
    return []
'''

_VALI_CODE = '''
def solve(nums, target):
    """Strict validation contract with invariant checks."""
    if not isinstance(nums, list):
        raise TypeError("nums must be a list")
    if len(nums) < 2:
        raise ValueError("nums must have at least 2 elements")
    seen = {}
    for i, n in enumerate(nums):
        diff = target - n
        if diff in seen:
            return [seen[diff], i]
        seen[n] = i
    return []
'''


@register
class TwoSumPack(ChallengePack):
    key = "two_sum"
    name = "Two Sum (Optimal Lookup)"
    keywords = ("two sum", "two-sum", "pair that adds", "sum up to target", "target array")
    min_score = 2

    def proposals(self, problem_title, problem_description, constraints) -> List[PackProposal]:
        return [
            PackProposal(
                agent_id="ARCHITECT",
                title="Defensive Modular Lookup Table",
                approach="Type-guards the entry point, then resolves complements through a single "
                         "hash index with clear module boundaries.",
                code=_ARCH_CODE.strip(),
                assumptions=["At most one valid pair exists", "nums is a list of numbers"],
                risks=["Silently returns [] for invalid input instead of raising — callers cannot "
                       "distinguish 'no pair' from 'bad input'."],
                expected_outcome="O(N) lookup with defensive input guards.",
                confidence=0.90,
            ),
            PackProposal(
                agent_id="OPTIMIZER",
                title="Single-Pass Early-Termination Hashing",
                approach="Minimal instruction count: one dict, one loop, immediate return on first "
                         "complement hit — no type checks, no extra allocations.",
                code=_OPT_CODE.strip(),
                assumptions=["Input already conforms to the declared types"],
                risks=["No validation whatsoever: non-list inputs raise raw TypeError deep inside "
                       "the loop.", "Unbounded memory for pathological inputs."],
                expected_outcome="Fastest possible average-case throughput.",
                confidence=0.97,
            ),
            PackProposal(
                agent_id="CRITIC",
                title="Pairwise Quadratic Audit Scan",
                approach="Enumerates every pair to guarantee completeness and to expose how badly a "
                         "quadratic scan degrades as N grows.",
                code=_CRIT_CODE.strip(),
                assumptions=["N stays small (< 1000) in production"],
                risks=["O(N^2) runtime — will time out on inputs beyond a few thousand elements.",
                       "No input validation at all."],
                expected_outcome="Correct but catastrophically slow at scale.",
                confidence=0.55,
            ),
            PackProposal(
                agent_id="INNOVATOR",
                title="Sorted Two-Pointer Journal",
                approach="Sorts value/index pairs once, then converges with two pointers — O(N log N) "
                         "with a deterministic, explainable trace.",
                code=_INNO_CODE.strip(),
                assumptions=["Sorting cost is acceptable relative to lookup"],
                risks=["O(N log N) plus O(N) extra memory for the index journal.",
                       "Raises TypeError on non-numeric elements during sort."],
                expected_outcome="Predictable runtime independent of input distribution.",
                confidence=0.79,
            ),
            PackProposal(
                agent_id="VALIDATOR",
                title="Contract-Enforced Complement Index",
                approach="Explicit TypeError/ValueError contracts on entry, invariant checks on "
                         "output, single-pass complement index underneath.",
                code=_VALI_CODE.strip(),
                assumptions=["Contract violations must fail loudly rather than degrade silently"],
                risks=["Validation adds a small constant cost to the hot path."],
                expected_outcome="Zero undefined behaviour on any input shape.",
                confidence=0.95,
            ),
        ]

    def tests(self, problem_title, problem_description, constraints) -> List[PackTest]:
        return [
            PackTest(
                name="Basic Two Sum Match",
                category="Functional",
                input_data="solve([2, 7, 11, 15], 9)",
                expected_output="[0, 1]",
                runner_code="print(solve([2, 7, 11, 15], 9))",
            ),
            PackTest(
                name="Negative & Zero Complement Match",
                category="Edge Case",
                input_data="solve([-3, 4, 3, 90], 0)",
                expected_output="[0, 2]",
                runner_code="print(solve([-3, 4, 3, 90], 0))",
            ),
            PackTest(
                name="Adversarial Duplicate Values",
                category="Edge Case",
                input_data="solve([3, 3], 6) — same element must not be used twice",
                expected_output="[0, 1]",
                runner_code="print(solve([3, 3], 6))",
            ),
            PackTest(
                name="No-Solution Absence Contract",
                category="Functional",
                input_data="solve([1, 2, 3], 100) — must return an empty result, not hang or crash",
                expected_output="[]",
                runner_code="print(solve([1, 2, 3], 100))",
            ),
            PackTest(
                name="Quadratic Blow-Up Stress Test (N=12000, pair at end)",
                category="Adversarial Stress",
                input_data="solve(list(range(12000)), 23997) — worst case for pairwise scanning",
                expected_output="[11998, 11999]",
                is_stress=True,
                runner_code="""
nums = list(range(12000))
print(solve(nums, 23997))
""",
            ),
        ]

    # ------------------------------------------------------------------
    # Demanded tests (challenge-resolution probes).  Run only against the
    # proposal the challenge targets.
    # ------------------------------------------------------------------
    def demanded_tests(self):
        return {
            "Edge Case": PackTest(
                name="Demanded · Edge Case · hostile input control probe",
                category="Edge Case",
                input_data="Six malformed inputs (empty, None, str, mixed list, int, dict) — each "
                           "must return a list or raise a typed contract error, never crash wildly",
                expected_output="EDGE_CONTROLLED",
                runner_code="""
bad = 0
for arg in ([], None, "abc", [1, "x"], 42, {"a": 1}):
    try:
        r = solve(arg, 9)
        if not isinstance(r, list):
            bad += 1
    except (TypeError, ValueError):
        pass
    except Exception:
        bad += 1
print("EDGE_CONTROLLED" if bad == 0 else "EDGE_UNCONTROLLED:%d" % bad)
""",
            ),
            "Performance": PackTest(
                name="Demanded · Performance · quadratic growth probe",
                category="Performance",
                input_data="Solve N=800 vs N=4000 (unique pair at the end) — latency must not grow "
                           "quadratically with input size",
                expected_output="SCALING_OK",
                is_stress=True,
                runner_code="""
import time

def timed(n):
    nums = list(range(n))
    target = 2 * n - 3          # unique pair (n-2, n-1), found last
    t0 = time.perf_counter()
    solve(nums, target)
    return time.perf_counter() - t0

small = timed(800)
large = timed(4000)
ratio = large / max(small, 1e-9)
print("SCALING_OK" if ratio < 6.0 else "SCALING_EXCEEDED:%.1fx" % ratio)
""",
            ),
        }

    def red_team_tests(self):
        return {
            "Edge Case": PackTest(
                name="Red Team · Edge Case · hostile input battery",
                category="Edge Case",
                input_data="Expanded hostile battery: empty, None, str, mixed list, int, dict, set, "
                           "bytes, nested list, range object",
                expected_output="EDGE_CONTROLLED",
                runner_code="""
bad = 0
for arg in ([], None, "abc", [1, "x"], 42, {"a": 1}, {1, 2}, b"xy",
            [[1, 2]], range(3)):
    try:
        r = solve(arg, 9)
        if not isinstance(r, list):
            bad += 1
    except (TypeError, ValueError):
        pass
    except Exception:
        bad += 1
print("EDGE_CONTROLLED" if bad == 0 else "EDGE_UNCONTROLLED:%d" % bad)
""",
            ),
            "Performance": PackTest(
                name="Red Team · Performance · quadratic growth (harsh)",
                category="Performance",
                input_data="Solve N=600 vs N=6000 — hostile volume version of the growth probe",
                expected_output="SCALING_OK",
                is_stress=True,
                runner_code="""
import time

def timed(n):
    nums = list(range(n))
    target = 2 * n - 3
    t0 = time.perf_counter()
    solve(nums, target)
    return time.perf_counter() - t0

small = timed(600)
large = timed(6000)
ratio = large / max(small, 1e-9)
print("SCALING_OK" if ratio < 5.0 else "SCALING_EXCEEDED:%.1fx" % ratio)
""",
            ),
        }
