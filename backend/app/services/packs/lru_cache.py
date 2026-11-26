"""LRU Cache challenge pack (preserves the original five distinct implementations)."""
from __future__ import annotations

from typing import List

from app.services.packs.base import ChallengePack, PackProposal, PackTest, register

_ARCH_CODE = '''
class LRUCache:
    """Doubly-linked sentinel boundary design."""

    def __init__(self, capacity: int):
        self.capacity = max(1, capacity)
        self.cache = {}
        self.head = {"key": None, "val": None, "prev": None, "next": None}
        self.tail = {"key": None, "val": None, "prev": None, "next": None}
        self.head["next"] = self.tail
        self.tail["prev"] = self.head

    def _remove(self, node):
        prev_node = node["prev"]
        next_node = node["next"]
        prev_node["next"] = next_node
        next_node["prev"] = prev_node

    def _add_to_front(self, node):
        node["next"] = self.head["next"]
        node["prev"] = self.head
        self.head["next"]["prev"] = node
        self.head["next"] = node

    def get(self, key: int) -> int:
        if key not in self.cache:
            return -1
        node = self.cache[key]
        self._remove(node)
        self._add_to_front(node)
        return node["val"]

    def put(self, key: int, value: int) -> None:
        if key in self.cache:
            node = self.cache[key]
            node["val"] = value
            self._remove(node)
            self._add_to_front(node)
        else:
            if len(self.cache) >= self.capacity:
                lru = self.tail["prev"]
                self._remove(lru)
                del self.cache[lru["key"]]
            new_node = {"key": key, "val": value, "prev": None, "next": None}
            self.cache[key] = new_node
            self._add_to_front(new_node)
'''

_OPT_CODE = '''
from collections import OrderedDict


class LRUCache:
    """C-level ordered map vectorisation."""

    def __init__(self, capacity: int):
        self.capacity = capacity
        self.cache = OrderedDict()

    def get(self, key: int) -> int:
        if key not in self.cache:
            return -1
        self.cache.move_to_end(key)
        return self.cache[key]

    def put(self, key: int, value: int) -> None:
        if key in self.cache:
            self.cache.move_to_end(key)
        self.cache[key] = value
        if len(self.cache) > self.capacity:
            self.cache.popitem(last=False)
'''

_CRIT_CODE = '''
class LRUCache:
    """Timestamp-based state machine (monotonic epoch tracking)."""

    def __init__(self, capacity: int):
        self.capacity = capacity
        self.cache = {}
        self.timestamps = {}
        self.timer = 0

    def get(self, key: int) -> int:
        if key not in self.cache:
            return -1
        self.timer += 1
        self.timestamps[key] = self.timer
        return self.cache[key]

    def put(self, key: int, value: int) -> None:
        self.timer += 1
        if key not in self.cache and len(self.cache) >= self.capacity:
            oldest_key = min(self.timestamps, key=self.timestamps.get)
            del self.cache[oldest_key]
            del self.timestamps[oldest_key]
        self.cache[key] = value
        self.timestamps[key] = self.timer
'''

_INNO_CODE = '''
class LRUCache:
    """List-journal eviction queue with an explicit recency journal."""

    def __init__(self, capacity: int):
        self.cap = capacity
        self.data = {}
        self.freq = []

    def get(self, key: int) -> int:
        if key in self.data:
            self.freq.remove(key)
            self.freq.append(key)
            return self.data[key]
        return -1

    def put(self, key: int, value: int) -> None:
        if key in self.data:
            self.freq.remove(key)
        elif len(self.data) >= self.cap:
            evict = self.freq.pop(0)
            del self.data[evict]
        self.data[key] = value
        self.freq.append(key)
'''

_VALI_CODE = '''
from collections import OrderedDict


class LRUCache:
    """Contract-guarded defensive store with capacity invariants."""

    def __init__(self, capacity: int):
        if not isinstance(capacity, int) or isinstance(capacity, bool):
            raise TypeError("Capacity must be an integer")
        if capacity < 1:
            raise ValueError("Capacity must be >= 1")
        self.capacity = capacity
        self._store = OrderedDict()

    def get(self, key: int) -> int:
        if key not in self._store:
            return -1
        self._store.move_to_end(key, last=True)
        return self._store[key]

    def put(self, key: int, value: int) -> None:
        if key in self._store:
            self._store.move_to_end(key, last=True)
        self._store[key] = value
        if len(self._store) > self.capacity:
            self._store.popitem(last=False)
        assert len(self._store) <= self.capacity, "Invariant violated"
'''


@register
class LRUCachePack(ChallengePack):
    key = "lru_cache"
    name = "LRU Cache (O(1) Memory Engine)"
    keywords = ("lru", "cache", "eviction", "evict", "recently used", "capacity", "get(key)")
    min_score = 2

    def proposals(self, problem_title, problem_description, constraints) -> List[PackProposal]:
        return [
            PackProposal(
                agent_id="ARCHITECT",
                title="Doubly-Linked Sentinel Boundary Design",
                approach="Encapsulates state with dummy head/tail sentinel nodes, decoupling traversal "
                         "from boundary evictions and protecting against null pointers.",
                code=_ARCH_CODE.strip(),
                assumptions=["Capacity is a positive integer >= 1", "Operations are strictly serial"],
                risks=["Silently coerces capacity < 1 to 1 instead of rejecting it (caller intent mutated).",
                       "Memory overhead of bidirectional pointers in dict nodes."],
                expected_outcome="Deterministic O(1) get and put with zero boundary exception risk.",
                confidence=0.94,
            ),
            PackProposal(
                agent_id="OPTIMIZER",
                title="C-Level Ordered Map Vectorisation",
                approach="Leverages the internal C-level hash table with doubly-linked entries for "
                         "zero-Python-overhead O(1) mutations and cache locality.",
                code=_OPT_CODE.strip(),
                assumptions=["OrderedDict C-extensions available", "Keys are hashable primitives"],
                risks=["Accepts capacity <= 0 without complaint; every put immediately self-evicts.",
                       "Less customisability if specialised node telemetry or locking is required."],
                expected_outcome="Maximum raw execution throughput with minimum allocations.",
                confidence=0.98,
            ),
            PackProposal(
                agent_id="CRITIC",
                title="Timestamp-Based State Machine",
                approach="Records global monotonic epoch timestamps for each access, exposing linear "
                         "eviction behaviour to verify that benchmarking detects it.",
                code=_CRIT_CODE.strip(),
                assumptions=["Monotonic counter will not overflow", "Eviction frequency is low"],
                risks=["O(N) min() scan on every eviction once full — catastrophic degradation at scale.",
                       "No contract validation on capacity (negative capacity corrupts eviction)."],
                expected_outcome="Functional on small datasets but prone to latency spikes.",
                confidence=0.62,
            ),
            PackProposal(
                agent_id="INNOVATOR",
                title="List-Journal Eviction Queue",
                approach="Dual structure using an explicit journal array for an auditable, human-readable "
                         "recency history of every key.",
                code=_INNO_CODE.strip(),
                assumptions=["Journal list fits comfortably in memory", "Remove-by-value is fast enough for small N"],
                risks=["list.remove() is O(N) — quadratic penalties under heavy get bursts.",
                       "pop(0) on an empty journal raises IndexError for capacity <= 0."],
                expected_outcome="Clear chronological debug trail with moderate throughput.",
                confidence=0.81,
            ),
            PackProposal(
                agent_id="VALIDATOR",
                title="Contract-Guarded Defensive Store",
                approach="Explicit ValueError/TypeError contracts on entry points plus an internal capacity "
                         "invariant, coupled with OrderedDict O(1) mutations.",
                code=_VALI_CODE.strip(),
                assumptions=["Capacity > 0 strictly verified on instantiation", "Data types adhere to specification"],
                risks=["Slight validation overhead on construction (negligible on hot path)."],
                expected_outcome="Highest verification reliability, zero undefined state transitions.",
                confidence=0.96,
            ),
        ]

    def tests(self, problem_title, problem_description, constraints) -> List[PackTest]:
        return [
            PackTest(
                name="Standard Capacity Eviction Contract",
                category="Functional",
                input_data="cache = LRUCache(2); put(1,1); put(2,2); get(1); put(3,3); get(2); put(4,4); get(1); get(3); get(4)",
                expected_output="[1, -1, -1, 3, 4]",
                runner_code="""
cache = LRUCache(2)
cache.put(1, 1)
cache.put(2, 2)
g1 = cache.get(1)
cache.put(3, 3)
g2 = cache.get(2)
cache.put(4, 4)
g1_again = cache.get(1)
g3 = cache.get(3)
g4 = cache.get(4)
print([g1, g2, g1_again, g3, g4])
""",
            ),
            PackTest(
                name="Zero Key Miss & Overwrite Test",
                category="Edge Case",
                input_data="cache = LRUCache(1); put(10,100); put(10,200); get(10); get(99)",
                expected_output="[200, -1]",
                runner_code="""
cache = LRUCache(1)
cache.put(10, 100)
cache.put(10, 200)
g10 = cache.get(10)
g99 = cache.get(99)
print([g10, g99])
""",
            ),
            PackTest(
                name="Hostile Capacity Contract (capacity = 0)",
                category="Security",
                input_data="LRUCache(0).put(1, 1) with spec constraint 'capacity must be >= 1'",
                expected_output='["CONTRACT_REJECTED", "CRASH:ValueError", "CRASH:IndexError", "CRASH:TypeError"]',
                hostile=True,
                runner_code="""
try:
    c = LRUCache(0)
    c.put(1, 1)
    print("OK:%s" % c.get(1))
except (ValueError, TypeError):
    print("CONTRACT_REJECTED")
except Exception as e:
    print("CRASH:%s" % type(e).__name__)
""",
            ),
            PackTest(
                name="High-Throughput Adversarial Stress Test (5000 ops)",
                category="Adversarial Stress",
                input_data="5000 interleaved put/get operations with capacity = 500",
                expected_output="STRESS_PASSED",
                is_stress=True,
                runner_code="""
cache = LRUCache(500)
for i in range(5000):
    cache.put(i % 700, i)
    _ = cache.get(i % 700)
print("STRESS_PASSED")
""",
            ),
            PackTest(
                name="Recency Order After Touches (LRU must evict untouched key)",
                category="Functional",
                input_data="capacity=3; put 1,2,3; touch 1 then 2; put 4 -> key 3 is least-recent and must be evicted",
                expected_output="[-1, 20, 40]",
                runner_code="""
cache = LRUCache(3)
cache.put(1, 10)
cache.put(2, 20)
cache.put(3, 30)
cache.get(1)
cache.get(2)
cache.put(4, 40)
print([cache.get(3), cache.get(2), cache.get(4)])
""",
            ),
        ]

    # ------------------------------------------------------------------
    # Demanded tests: the executable evidence required to RESOLVE a
    # challenge filed by the static analyser.  Only the challenge's target
    # proposal runs its probe, so a slow probe can never punish a
    # proposal that was not challenged for that weakness.
    # ------------------------------------------------------------------
    def demanded_tests(self):
        return {
            "Edge Case": PackTest(
                name="Demanded · Edge Case · hostile capacity contract",
                category="Edge Case",
                input_data="LRUCache(0), LRUCache(-5), LRUCache('x') must be rejected with a typed "
                           "contract error — not silently coerced and not crashed",
                expected_output="CONTRACT_ENFORCED",
                # Executed under python -O so a challenge claiming "asserts
                # are stripped in optimised bytecode" is actually tested.
                python_flags=("-O",),
                runner_code="""
strict = True
crashed = False
for cap in (0, -5, "x"):
    try:
        c = LRUCache(cap)
        c.put(1, 1)
        if c.capacity != cap:
            strict = False
    except (ValueError, TypeError):
        pass
    except Exception:
        crashed = True
print("CONTRACT_ENFORCED" if (strict and not crashed)
      else ("UNCONTROLLED_CRASH" if crashed else "SILENT_COERCION"))
""",
            ),
            "Performance": PackTest(
                name="Demanded · Performance · get-path scaling probe",
                category="Performance",
                input_data="Identical get volume (20000) against 200 vs 4000 live keys — latency "
                           "must not grow with key-space size",
                expected_output="SCALING_OK",
                is_stress=True,
                runner_code="""
import time

def burst(n_keys, n_gets):
    c = LRUCache(n_keys)
    for i in range(n_keys):
        c.put(i, i)
    t0 = time.perf_counter()
    for i in range(n_gets):
        c.get(i % n_keys)
    return time.perf_counter() - t0

small = burst(200, 20000)
large = burst(4000, 20000)
ratio = large / max(small, 1e-9)
print("SCALING_OK" if ratio < 4.0 else "SCALING_EXCEEDED:%.1fx" % ratio)
""",
            ),
            "Scalability": PackTest(
                name="Demanded · Scalability · eviction scale probe",
                category="Scalability",
                input_data="40000 puts at capacity 20000 — eviction must stay O(1) and finish "
                           "inside a 2.0s budget",
                expected_output="SCALE_OK",
                is_stress=True,
                runner_code="""
import time
c = LRUCache(20000)
t0 = time.perf_counter()
for i in range(40000):
    c.put(i, i)
dt = time.perf_counter() - t0
print("SCALE_OK" if dt < 2.0 else "SCALE_EXCEEDED:%.2fs" % dt)
""",
            ),
        }

    def red_team_tests(self):
        """Harsher variants: hostile capacity battery and bigger scale budgets."""
        return {
            "Edge Case": PackTest(
                name="Red Team · Edge Case · hostile capacity battery",
                category="Edge Case",
                input_data="Battery of invalid capacities (0, -5, 'x', None, 1.5, True) under "
                           "python -O — every one must raise a typed contract error",
                expected_output="CONTRACT_ENFORCED",
                python_flags=("-O",),
                runner_code="""
accepted = 0
crashed = 0
for cap in (0, -5, "x", None, 1.5, True):
    try:
        c = LRUCache(cap)
        c.put(1, 1)
        accepted += 1
    except (ValueError, TypeError):
        pass
    except Exception:
        crashed += 1
print("CONTRACT_ENFORCED" if (accepted == 0 and crashed == 0)
      else ("UNCONTROLLED_CRASH" if crashed else "SILENT_COERCION"))
""",
            ),
            "Performance": PackTest(
                name="Red Team · Performance · get-path scaling (harsh)",
                category="Performance",
                input_data="40000 gets across 400 vs 8000 live keys — hostile volume version of "
                           "the standard scaling probe",
                expected_output="SCALING_OK",
                is_stress=True,
                runner_code="""
import time

def burst(n_keys, n_gets):
    c = LRUCache(n_keys)
    for i in range(n_keys):
        c.put(i, i)
    t0 = time.perf_counter()
    for i in range(n_gets):
        c.get(i % n_keys)
    return time.perf_counter() - t0

small = burst(400, 40000)
large = burst(8000, 40000)
ratio = large / max(small, 1e-9)
print("SCALING_OK" if ratio < 4.0 else "SCALING_EXCEEDED:%.1fx" % ratio)
""",
            ),
            "Scalability": PackTest(
                name="Red Team · Scalability · eviction scale (harsh)",
                category="Scalability",
                input_data="60000 puts at capacity 30000 — hostile volume eviction probe, 2.5s budget",
                expected_output="SCALE_OK",
                is_stress=True,
                runner_code="""
import time
c = LRUCache(30000)
t0 = time.perf_counter()
for i in range(60000):
    c.put(i, i)
dt = time.perf_counter() - t0
print("SCALE_OK" if dt < 2.5 else "SCALE_EXCEEDED:%.2fs" % dt)
""",
            ),
        }
