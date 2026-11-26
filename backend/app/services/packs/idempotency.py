"""
Concurrent duplicate-transaction API challenge pack.

This pack backs the competition end-to-end scenario:
"Design an API that handles concurrent requests while preventing duplicate
transactions."

Shared contract for every proposal:
    TransactionAPI().submit(tx_id: str, amount: float) -> str
        returns "ACCEPTED" | "DUPLICATE" | "INVALID"
        - first valid submission of an id  -> "ACCEPTED"
        - any later/concurrent duplicate   -> "DUPLICATE"
        - malformed id or amount           -> "INVALID"
        - must be safe under concurrent submission from many threads
"""
from __future__ import annotations

from typing import List

from app.services.packs.base import ChallengePack, PackProposal, PackTest, register

_ARCH_CODE = '''
import threading


class TransactionAPI:
    """Layered architecture: validation -> dedupe port -> ledger repository."""

    MAX_ID_LEN = 256

    def __init__(self):
        self._locks = {}
        self._locks_guard = threading.Lock()
        self._accepted = {}

    def _lock_for(self, tx_id):
        with self._locks_guard:
            if tx_id not in self._locks:
                self._locks[tx_id] = threading.Lock()
            return self._locks[tx_id]

    @staticmethod
    def _valid(tx_id, amount):
        if not isinstance(tx_id, str) or not tx_id or len(tx_id) > TransactionAPI.MAX_ID_LEN:
            return False
        if isinstance(amount, bool) or not isinstance(amount, (int, float)):
            return False
        if not (amount > 0):
            return False
        return True

    def submit(self, tx_id, amount):
        if not self._valid(tx_id, amount):
            return "INVALID"
        with self._lock_for(tx_id):
            if tx_id in self._accepted:
                return "DUPLICATE"
            self._accepted[tx_id] = float(amount)
        return "ACCEPTED"
'''

_OPT_CODE = '''
import threading


class TransactionAPI:
    """Striped-hot-path design: one coarse lock, zero allocation on the fast path."""

    def __init__(self):
        self._lock = threading.Lock()
        self._seen = set()

    def submit(self, tx_id, amount):
        if not isinstance(tx_id, str) or not tx_id or len(tx_id) > 256:
            return "INVALID"
        if isinstance(amount, bool) or not isinstance(amount, (int, float)) or not amount > 0:
            return "INVALID"
        with self._lock:
            if tx_id in self._seen:
                return "DUPLICATE"
            self._seen.add(tx_id)
        return "ACCEPTED"
'''

_CRIT_CODE = '''
import time


class TransactionAPI:
    """Bounded dedupe window with a simulated remote-ledger round trip."""

    WINDOW = 1000

    def __init__(self):
        self.processed = {}
        self.order = []

    def submit(self, tx_id, amount):
        if not isinstance(tx_id, str) or not tx_id or len(tx_id) > 256:
            return "INVALID"
        if isinstance(amount, bool) or not isinstance(amount, (int, float)) or not amount > 0:
            return "INVALID"
        # Check-then-act: the id is inspected before the ledger call completes.
        if tx_id in self.processed:
            return "DUPLICATE"
        time.sleep(0.001)  # simulated remote ledger round-trip
        self.processed[tx_id] = True
        self.order.append(tx_id)
        if len(self.order) > self.WINDOW:
            old = self.order.pop(0)
            del self.processed[old]
        return "ACCEPTED"
'''

_INNO_CODE = '''
import threading


class TransactionAPI:
    """Append-only transaction journal: every decision stays auditable."""

    def __init__(self):
        self._journal = []
        self._lock = threading.Lock()

    def submit(self, tx_id, amount):
        if not isinstance(tx_id, str) or not tx_id or len(tx_id) > 256:
            return "INVALID"
        if isinstance(amount, bool) or not isinstance(amount, (int, float)) or not amount > 0:
            return "INVALID"
        with self._lock:
            if tx_id in self._journal:
                return "DUPLICATE"
            self._journal.append(tx_id)
        return "ACCEPTED"
'''

_VALI_CODE = '''
import threading


class TransactionAPI:
    """Explicit three-state machine (NEW -> COMMITTED) with strict contracts."""

    MAX_ID_LEN = 256

    def __init__(self):
        self._state = {}
        self._mutex = threading.RLock()

    def _validate(self, tx_id, amount):
        if not isinstance(tx_id, str):
            raise TypeError("tx_id must be a string")
        if tx_id == "" or len(tx_id) > self.MAX_ID_LEN:
            return False
        if isinstance(amount, bool) or not isinstance(amount, (int, float)):
            return False
        if not (amount > 0) or amount != amount:
            return False
        return True

    def submit(self, tx_id, amount):
        try:
            ok = self._validate(tx_id, amount)
        except TypeError:
            return "INVALID"
        if not ok:
            return "INVALID"
        with self._mutex:
            current = self._state.get(tx_id)
            if current == "COMMITTED":
                return "DUPLICATE"
            self._state[tx_id] = "COMMITTED"
        return "ACCEPTED"
'''


@register
class IdempotentTransactionPack(ChallengePack):
    key = "idempotent_transactions"
    name = "Concurrent Idempotent Transaction API"
    keywords = (
        ("duplicate transaction", 3), ("duplicate requests", 3), ("idempot", 3),
        "duplicate", "transaction", "concurrent", "concurrency", "thread-safe",
        "thread safe", "race", "idempotent", "simultaneous",
    )
    min_score = 3
    #: This contract is explicitly about concurrent duplicate submission:
    #: enables race-condition analysis (TOCTOU / missing-lock findings).
    requires_thread_safety = True

    def proposals(self, problem_title, problem_description, constraints) -> List[PackProposal]:
        return [
            PackProposal(
                agent_id="ARCHITECT",
                title="Layered Per-Key Lock Registry with Repository Port",
                approach="Validation, deduplication and persistence are separated behind explicit "
                         "interfaces; a guarded lock registry serialises only the colliding key so "
                         "unrelated transactions never contend.",
                code=_ARCH_CODE.strip(),
                assumptions=["Transaction ids are bounded to 256 characters",
                             "Amounts are positive finite numbers",
                             "One lock object per distinct id is acceptable memory-wise"],
                risks=["Lock registry grows unboundedly with distinct ids (never garbage-collected).",
                       "Two-lock acquisition (registry lock + key lock) adds a constant overhead."],
                expected_outcome="Linear scaling under contention: only same-key requests serialise.",
                confidence=0.93,
            ),
            PackProposal(
                agent_id="OPTIMIZER",
                title="Coarse-Lock Set Membership Fast Path",
                approach="Single critical section around a hash-set membership test — minimal "
                         "instruction count, one allocation, immediate early return on duplicate.",
                code=_OPT_CODE.strip(),
                assumptions=["Global throughput matters more than per-key parallelism",
                             "Duplicate detection is the only shared-state operation"],
                risks=["A single global lock serialises ALL submissions — throughput ceiling under "
                       "high concurrency.",
                       "Set of ids grows without bound (no TTL/eviction policy)."],
                expected_outcome="Fastest single-threaded latency; predictable but serialised.",
                confidence=0.97,
            ),
            PackProposal(
                agent_id="CRITIC",
                title="Bounded Dedupe Window with Async Ledger Write",
                approach="Only remembers the most recent WINDOW ids to bound memory, and performs a "
                         "simulated remote ledger call between checking and recording.",
                code=_CRIT_CODE.strip(),
                assumptions=["Duplicates only ever arrive within a short recent window",
                             "The remote ledger call is fast enough to be effectively atomic"],
                risks=["Check-then-act with no lock: concurrent submissions of the same id all "
                       "observe 'not yet processed' and all accept (race window = ledger latency).",
                       "Bounded window silently forgets older ids — duplicates are re-accepted once "
                       "the id scrolls out of the window."],
                expected_outcome="Bounded memory, but duplicate suppression is not guaranteed.",
                confidence=0.86,
            ),
            PackProposal(
                agent_id="INNOVATOR",
                title="Append-Only Auditable Transaction Journal",
                approach="Every accepted id is appended to an immutable journal that doubles as the "
                 "dedupe index — a fully replayable audit trail of decisions.",
                code=_INNO_CODE.strip(),
                assumptions=["Journal fits in memory for the deployment's lifetime",
                             "Linear scans are acceptable at current volume"],
                risks=["`tx_id in self._journal` is an O(N) list scan — dedupe cost grows linearly "
                       "with history (O(N^2) total over N submissions).",
                       "Journal never compacts; memory grows without bound."],
                expected_outcome="Perfect auditability with degrading lookup performance.",
                confidence=0.78,
            ),
            PackProposal(
                agent_id="VALIDATOR",
                title="Explicit COMMIT State Machine with Type Contracts",
                approach="Transactions move through an explicit NEW -> COMMITTED state machine "
                         "guarded by an RLock; every input is contract-checked and NaN/bool/type "
                         "confusion is rejected before any state is touched.",
                code=_VALI_CODE.strip(),
                assumptions=["State must never be mutated outside the mutex",
                             "Invalid input must be rejected deterministically, never raised"],
                risks=["Full state machine bookkeeping costs more memory than a bare set.",
                       "RLock re-entry cost is negligible but non-zero."],
                expected_outcome="Zero undefined transitions; strict rejection of malformed input.",
                confidence=0.95,
            ),
        ]

    def tests(self, problem_title, problem_description, constraints) -> List[PackTest]:
        return [
            PackTest(
                name="Sequential Duplicate Suppression",
                category="Functional",
                input_data='submit("TX-1", 10.0); submit("TX-1", 10.0); submit("TX-2", 20.0)',
                expected_output="ACCEPTED|DUPLICATE|ACCEPTED",
                runner_code="""
api = TransactionAPI()
r1 = api.submit("TX-1", 10.0)
r2 = api.submit("TX-1", 10.0)
r3 = api.submit("TX-2", 20.0)
print("%s|%s|%s" % (r1, r2, r3))
""",
            ),
            PackTest(
                name="Malformed Input Rejection Contract",
                category="Edge Case",
                input_data='submit("", 10.0); submit("TX-A", -5.0); submit("TX-A", 0); submit(12345, 10.0)',
                expected_output="INVALID|INVALID|INVALID|INVALID",
                runner_code="""
api = TransactionAPI()
r1 = api.submit("", 10.0)
r2 = api.submit("TX-A", -5.0)
r3 = api.submit("TX-A", 0)
r4 = api.submit(12345, 10.0)
print("%s|%s|%s|%s" % (r1, r2, r3, r4))
""",
            ),
            PackTest(
                name="Barrier-Synchronised Concurrent Single-Acceptance (8 threads)",
                category="Adversarial Stress",
                input_data="8 threads submit the same id simultaneously via threading.Barrier",
                expected_output="1/7",
                is_stress=True,
                runner_code="""
import threading
api = TransactionAPI()
results = []
results_lock = threading.Lock()
barrier = threading.Barrier(8)

def worker():
    barrier.wait()
    r = api.submit("TX-RACE", 99.0)
    with results_lock:
        results.append(r)

threads = [threading.Thread(target=worker) for _ in range(8)]
for t in threads:
    t.start()
for t in threads:
    t.join()
print("%d/%d" % (results.count("ACCEPTED"), results.count("DUPLICATE")))
""",
            ),
            PackTest(
                name="Hostile Input & Injection Safety",
                category="Security",
                input_data='SQL/HTML-shaped ids must be treated as opaque data; 300-char id and bool amount must be rejected',
                expected_output="ACCEPTED|ACCEPTED|INVALID|INVALID",
                hostile=True,
                runner_code="""
api = TransactionAPI()
r1 = api.submit("TX'; DROP TABLE users;--", 5.0)
r2 = api.submit("<script>alert(1)</script>", 5.0)
r3 = api.submit("X" * 300, 5.0)
r4 = api.submit("TX-B", True)
print("%s|%s|%s|%s" % (r1, r2, r3, r4))
""",
            ),
            PackTest(
                name="Duplicate-Volume Stress Test (4000 submissions, 2000 unique ids)",
                category="Adversarial Stress",
                input_data="Two full passes over 2000 distinct ids; exactly 2000 may ever be accepted",
                expected_output="2000",
                is_stress=True,
                runner_code="""
api = TransactionAPI()
accepted = 0
for i in range(2000):
    if api.submit("TX-S%d" % i, 1.0) == "ACCEPTED":
        accepted += 1
for i in range(2000):
    if api.submit("TX-S%d" % i, 1.0) == "ACCEPTED":
        accepted += 1
print(accepted)
""",
            ),
        ]

    # ------------------------------------------------------------------
    # Demanded tests (challenge-resolution probes).  Run only against the
    # proposal the challenge targets.
    # ------------------------------------------------------------------
    def demanded_tests(self):
        return {
            "Concurrency": PackTest(
                name="Demanded · Concurrency · barrier race single-acceptance",
                category="Concurrency",
                input_data="8 barrier-synchronised threads submit the same id — exactly one may "
                           "ever be ACCEPTED",
                expected_output="1/7",
                is_stress=True,
                runner_code="""
import threading
api = TransactionAPI()
results = []
results_lock = threading.Lock()
barrier = threading.Barrier(8)

def worker():
    barrier.wait()
    r = api.submit("TX-RACE", 99.0)
    with results_lock:
        results.append(r)

threads = [threading.Thread(target=worker) for _ in range(8)]
for t in threads:
    t.start()
for t in threads:
    t.join()
print("%d/%d" % (results.count("ACCEPTED"), results.count("DUPLICATE")))
""",
            ),
            "Performance": PackTest(
                name="Demanded · Performance · dedupe scaling probe",
                category="Performance",
                input_data="Same duplicate-check volume over a 200-id history vs a 4000-id history "
                           "— latency must not grow with history size",
                expected_output="DEDUPE_SCALES",
                is_stress=True,
                runner_code="""
import time

def burst(n_ids, passes):
    api = TransactionAPI()
    for i in range(n_ids):
        api.submit("TX-P%d" % i, 1.0)
    t0 = time.perf_counter()
    for p in range(passes):
        for i in range(n_ids):
            api.submit("TX-P%d" % i, 1.0)
    return time.perf_counter() - t0

small = burst(200, 5)     # 1000 duplicate checks over <=200-entry history
large = burst(4000, 1)    # 4000 duplicate checks over 4000-entry history
ratio = large / max(small, 1e-9)
print("DEDUPE_SCALES" if ratio < 6.0 else "DEDUPE_EXCEEDED:%.1fx" % ratio)
""",
            ),
        }

    def red_team_tests(self):
        return {
            "Concurrency": PackTest(
                name="Red Team · Concurrency · 16-thread triple-id race battery",
                category="Concurrency",
                input_data="3 ids x 16 barrier-synchronised threads each — every id must be "
                           "accepted exactly once",
                expected_output="RACE_CLEAN",
                is_stress=True,
                runner_code="""
import threading
api = TransactionAPI()
counts = {}
counts_lock = threading.Lock()
ids = ["TX-A", "TX-B", "TX-C"]
THREADS = 16
barrier = threading.Barrier(THREADS * len(ids))

def worker(tx):
    barrier.wait()
    r = api.submit(tx, 5.0)
    with counts_lock:
        bucket = counts.setdefault(tx, {})
        bucket[r] = bucket.get(r, 0) + 1

threads = [threading.Thread(target=worker, args=(tx,))
           for tx in ids for _ in range(THREADS)]
for t in threads:
    t.start()
for t in threads:
    t.join()
clean = all(counts.get(tx, {}).get("ACCEPTED", 0) == 1
            and sum(counts.get(tx, {}).values()) == THREADS for tx in ids)
print("RACE_CLEAN" if clean else "RACE_BROKEN:%s" % counts)
""",
            ),
            "Performance": PackTest(
                name="Red Team · Performance · dedupe scaling (harsh)",
                category="Performance",
                input_data="Hostile volume: 400 duplicates over 400-entry history vs 8000 "
                           "duplicates over 8000-entry history",
                expected_output="DEDUPE_SCALES",
                is_stress=True,
                runner_code="""
import time

def burst(n_ids, passes):
    api = TransactionAPI()
    for i in range(n_ids):
        api.submit("TX-Q%d" % i, 1.0)
    t0 = time.perf_counter()
    for p in range(passes):
        for i in range(n_ids):
            api.submit("TX-Q%d" % i, 1.0)
    return time.perf_counter() - t0

small = burst(400, 5)
large = burst(8000, 1)
ratio = large / max(small, 1e-9)
print("DEDUPE_SCALES" if ratio < 5.0 else "DEDUPE_EXCEEDED:%.1fx" % ratio)
""",
            ),
        }
