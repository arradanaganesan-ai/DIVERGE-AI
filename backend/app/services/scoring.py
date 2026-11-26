"""Evidence-only scoring.

Every number produced here is derived from *executed* evidence: test
outcomes from the isolated sandbox, wall-clock timings measured during
those runs, and static-analysis findings computed from the actual
proposal source code.  Nothing in this module reads an ``agent_id`` or
an agent's self-reported confidence, and no baseline constants (such as
"88.4") are used to fill in missing data.

The only configurable inputs are the category weights, a minimum score
threshold and a functional-correctness floor.  Changing the weights can
reorder the leaderboard, but it can never turn an unverified run into a
verified one: the winner rules below are hard gates, not weightings.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

DEFAULT_WEIGHTS: dict[str, float] = {
    "functional_correctness": 35.0,
    "coverage": 20.0,
    "performance": 15.0,
    "reliability": 15.0,
    "security": 10.0,
    "maintainability": 5.0,
}

DEFAULT_MIN_SCORE = 75.0
DEFAULT_FUNCTIONAL_FLOOR = 90.0

#: Legacy weight keys (from earlier releases / frontend payloads) mapped to
#: the canonical category names used here.
WEIGHT_ALIASES = {
    "test_coverage": "coverage",
    "coverage_rate": "coverage",
    "security_and_risk": "security",
    "security_risk": "security",
    "performance_score": "performance",
}

# A proposal slower than this per-op baseline starts losing points even
# if it is the fastest in the run: absolute slowness is real evidence.
ABSOLUTE_SLOW_BUDGET_SECONDS = 0.5


@dataclass
class ProposalEvidence:
    """Everything the scorer needs for one proposal.

    ``executions`` are dicts with ``status``/``name`` keys as produced by
    the orchestrator's sandbox loop.  ``body_times`` are per-op wall
    times in seconds measured by the sandbox (``None`` when a test did
    not report timing, e.g. it crashed before finishing).
    """

    proposal_id: str
    executions: list[dict[str, Any]] = field(default_factory=list)
    body_times: list[float] = field(default_factory=list)
    maintainability_score: float = 50.0
    security_score: float = 100.0
    hostile_test_passed: bool | None = None  # None = no hostile test executed

    @property
    def planned(self) -> int:
        return len(self.executions)

    @property
    def executed(self) -> int:
        return sum(1 for e in self.executions if e.get("status") in
                   ("PASSED", "FAILED", "ERROR"))

    @property
    def passed(self) -> int:
        return sum(1 for e in self.executions if e.get("status") == "PASSED")

    @property
    def failed(self) -> int:
        return sum(1 for e in self.executions if e.get("status") == "FAILED")

    @property
    def errors(self) -> int:
        return sum(1 for e in self.executions if e.get("status") == "ERROR")

    @property
    def pass_rate(self) -> float:
        if not self.planned:
            return 0.0
        return self.passed / self.planned

    @property
    def coverage_rate(self) -> float:
        if not self.planned:
            return 0.0
        return self.executed / self.planned

    @property
    def avg_body_time(self) -> float | None:
        times = [t for t in self.body_times if t is not None]
        if not times:
            return None
        return sum(times) / len(times)

    @property
    def hostile_rate(self) -> float | None:
        return None if self.hostile_test_passed is None else (
            100.0 if self.hostile_test_passed else 0.0)


@dataclass
class ScoreBreakdown:
    proposal_id: str
    metrics: dict[str, float]
    contributions: dict[str, float]
    total: float
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "proposal_id": self.proposal_id,
            "metrics": {k: round(v, 2) for k, v in self.metrics.items()},
            "contributions": {k: round(v, 2) for k, v in self.contributions.items()},
            "total": round(self.total, 2),
            "notes": list(self.notes),
        }


@dataclass
class WinnerDecision:
    winner_agent: str | None
    status_label: str  # VERIFIED WINNER / NO VERIFIED WINNER
    eligible: bool
    reasons: list[str] = field(default_factory=list)
    checks: list[dict[str, Any]] = field(default_factory=list)
    min_score: float = DEFAULT_MIN_SCORE
    functional_floor: float = DEFAULT_FUNCTIONAL_FLOOR
    #: Best-scoring proposal even when it failed a gate. Reported as
    #: "top-ranked (unverified)" — it is NOT a winner.
    leader_agent: str | None = None
    leader_score: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "winner_agent": self.winner_agent,
            "status_label": self.status_label,
            "eligible": self.eligible,
            "reasons": list(self.reasons),
            "checks": list(self.checks),
            "min_score": self.min_score,
            "functional_floor": self.functional_floor,
            "leader_agent": self.leader_agent,
            "leader_score": round(self.leader_score, 2),
        }


def normalize_config(config: dict[str, Any] | None) -> dict[str, Any]:
    """Validate + normalise user weights.  Unknown keys are ignored,
    missing keys fall back to defaults, weights are scaled to sum 100."""
    cfg = dict(config or {})
    raw_weights = dict(cfg.get("weights") if isinstance(cfg.get("weights"), dict) else {})
    # Accept legacy key names (test_coverage, security_and_risk, ...) and
    # flat configs where the weights dict is the config itself.
    for legacy, canonical in WEIGHT_ALIASES.items():
        if legacy in raw_weights and canonical not in raw_weights:
            raw_weights[canonical] = raw_weights.pop(legacy)
    if not raw_weights:
        # Config may be the weights dict itself: {"functional_correctness": 0.35, ...}
        candidate = {k: v for k, v in cfg.items() if k in DEFAULT_WEIGHTS or k in WEIGHT_ALIASES}
        for legacy, canonical in WEIGHT_ALIASES.items():
            if legacy in candidate and canonical not in candidate:
                candidate[canonical] = candidate.pop(legacy)
        raw_weights = candidate
    weights: dict[str, float] = {}
    for key, default in DEFAULT_WEIGHTS.items():
        try:
            value = float(raw_weights.get(key, default))
        except (TypeError, ValueError):
            value = default
        weights[key] = max(0.0, value)
    total = sum(weights.values())
    if total <= 0:  # degenerate config -> fall back to defaults entirely
        weights = dict(DEFAULT_WEIGHTS)
        total = sum(weights.values())
    weights = {k: v * 100.0 / total for k, v in weights.items()}

    def _float(key: str, default: float) -> float:
        try:
            value = float(cfg.get(key, default))
        except (TypeError, ValueError):
            value = default
        return value

    return {
        "weights": weights,
        "min_score": _float("min_score", DEFAULT_MIN_SCORE),
        "functional_floor": _float("functional_floor", DEFAULT_FUNCTIONAL_FLOOR),
    }


def _metric_functional(ev: ProposalEvidence) -> float:
    return ev.pass_rate * 100.0


def _metric_coverage(ev: ProposalEvidence) -> float:
    return ev.coverage_rate * 100.0


def _metric_performance(ev: ProposalEvidence, best_time: float | None) -> tuple[float, str | None]:
    avg = ev.avg_body_time
    if avg is None or best_time is None or best_time <= 0:
        return 50.0, "no timing evidence — neutral baseline (not measured)"
    # Relative component: sqrt ratio so a 2x slowdown costs ~29 points.
    relative = 100.0 / (avg / best_time) ** 0.5
    # Absolute component: even the fastest proposal loses points when it
    # blows the per-op budget, because slowness is real evidence too.
    absolute = min(1.0, ABSOLUTE_SLOW_BUDGET_SECONDS / max(best_time, 1e-9))
    absolute = max(0.4, absolute)  # floor so it cannot dominate
    score = relative * (0.7 + 0.3 * absolute)
    note = None
    if absolute < 1.0:
        note = (f"absolute budget penalty: fastest op {best_time * 1000:.1f}ms "
                f"> {ABSOLUTE_SLOW_BUDGET_SECONDS * 1000:.0f}ms budget")
    return min(100.0, score), note


def _metric_reliability(ev: ProposalEvidence) -> float:
    if ev.executed == 0:
        # NOT TESTED entries are not evidence of reliability either:
        # nothing ran, so nothing is reliable.
        return 0.0
    # Errors (crashes/timeouts) hurt twice as much as failed assertions.
    score = 100.0 * (ev.executed - ev.failed - 2 * ev.errors) / ev.executed
    return max(0.0, min(100.0, score))


def _metric_security(ev: ProposalEvidence) -> float:
    hostile = ev.hostile_rate
    if hostile is None:
        return max(0.0, min(100.0, ev.security_score))
    return max(0.0, min(100.0, 0.7 * ev.security_score + 0.3 * hostile))


def _metric_maintainability(ev: ProposalEvidence) -> float:
    return max(0.0, min(100.0, ev.maintainability_score))


def weighted_total(metrics: dict[str, Any], config: dict[str, Any] | None) -> float:
    """Combine a metrics dict (canonical category keys) into one score
    using the configured weights.  Used by scoring *and* by the human
    override endpoint so re-weighting always goes through one code path.
    """
    cfg = normalize_config(config)
    weights = cfg["weights"]
    total = 0.0
    for key, weight in weights.items():
        try:
            value = float(metrics.get(key, 0.0))
        except (TypeError, ValueError):
            value = 0.0
        total += value * weight / 100.0
    return max(0.0, min(100.0, total))


def score_proposals(
    evidences: list[ProposalEvidence],
    config: dict[str, Any] | None = None,
) -> list[ScoreBreakdown]:
    """Score every proposal from its evidence.  Pure function of the
    evidence list: no agent identity, no cached/fabricated statistics."""
    cfg = normalize_config(config)
    weights = cfg["weights"]

    best_time: float | None = None
    for ev in evidences:
        avg = ev.avg_body_time
        if avg is not None and (best_time is None or avg < best_time):
            best_time = avg

    breakdowns: list[ScoreBreakdown] = []
    for ev in evidences:
        perf, perf_note = _metric_performance(ev, best_time)
        metrics = {
            "functional_correctness": _metric_functional(ev),
            "coverage": _metric_coverage(ev),
            "performance": perf,
            "reliability": _metric_reliability(ev),
            "security": _metric_security(ev),
            "maintainability": _metric_maintainability(ev),
        }
        notes: list[str] = []
        if perf_note:
            notes.append(perf_note)
        if ev.hostile_rate is None:
            notes.append("no hostile-input test executed — security from static analysis only")
        if ev.executed < ev.planned:
            notes.append(f"{ev.planned - ev.executed} planned test(s) never executed "
                         "(NOT TESTED) — counted against coverage, never as a pass")
        contributions = {
            key: metrics[key] * weights[key] / 100.0 for key in weights
        }
        total = sum(contributions.values())
        breakdowns.append(ScoreBreakdown(
            proposal_id=ev.proposal_id,
            metrics=metrics,
            contributions=contributions,
            total=total,
            notes=notes,
        ))
    return breakdowns


def decide_winner(
    breakdowns: list[ScoreBreakdown],
    evidence: list[ProposalEvidence],
    unresolved_critical: int | dict[str, int],
    config: dict[str, Any] | None = None,
    agent_by_proposal: dict[str, str] | None = None,
) -> WinnerDecision:
    """Hard-gate winner decision.

    Confidence never enters this function.  A proposal only becomes the
    VERIFIED WINNER when *every* gate passes; otherwise the run reports
    NO VERIFIED WINNER and names only an unverified top-ranked leader.

    ``unresolved_critical`` may be a per-proposal mapping (challenge
    counts are scoped to the proposal they target — one proposal's
    unresolved CRITICAL disqualifies *that* proposal, not its rivals) or
    a legacy run-wide integer applied to everyone.
    """
    cfg = normalize_config(config)
    min_score = cfg["min_score"]
    floor = cfg["functional_floor"]
    agent_by_proposal = agent_by_proposal or {}

    by_id = {b.proposal_id: b for b in breakdowns}
    ev_by_id = {e.proposal_id: e for e in evidence}
    if isinstance(unresolved_critical, dict):
        crit_by_pid: dict[str, int] = dict(unresolved_critical)
    else:
        crit_by_pid = {b.proposal_id: int(unresolved_critical or 0)
                       for b in breakdowns}

    checks_meta: list[tuple[str, str]] = [
        ("all_tests_executed", "every planned test was executed"),
        ("zero_failed", "zero FAILED tests"),
        ("zero_errors", "zero ERROR/crash tests"),
        ("critical_challenges_resolved", "no UNRESOLVED CRITICAL challenge against it"),
        ("min_score", f"total score >= {min_score:.0f}"),
        ("functional_floor", f"functional correctness >= {floor:.0f}"),
    ]

    eligible_ids: list[str] = []
    check_rows: list[dict[str, Any]] = []
    for bid, b in by_id.items():
        ev = ev_by_id.get(bid) or ProposalEvidence(proposal_id=bid)
        row: dict[str, Any] = {"proposal_id": bid, "checks": {}}
        row["checks"]["all_tests_executed"] = ev.executed >= ev.planned and ev.planned > 0
        row["checks"]["zero_failed"] = ev.failed == 0
        row["checks"]["zero_errors"] = ev.errors == 0
        row["checks"]["critical_challenges_resolved"] = crit_by_pid.get(bid, 0) == 0
        row["checks"]["min_score"] = b.total >= min_score
        row["checks"]["functional_floor"] = (
            b.metrics.get("functional_correctness", 0.0) >= floor)
        row["passed"] = all(row["checks"].values())
        check_rows.append(row)
        if row["passed"]:
            eligible_ids.append(bid)

    # Run-level gate: there must be *some* executed evidence at all.
    total_executed = sum(e.executed for e in evidence)
    run_gates_ok = total_executed > 0

    def _leader_id(pool: list[str]) -> str | None:
        if not pool:
            return None
        return max(pool, key=lambda pid: by_id[pid].total)

    def _agent(pid: str | None) -> str | None:
        if pid is None:
            return None
        return agent_by_proposal.get(pid) or pid

    if eligible_ids and run_gates_ok:
        winner = _agent(_leader_id(eligible_ids))
        failed_rows = [r for r in check_rows if not r["passed"]]
        reasons = ["all evidence gates passed"]
        if failed_rows:
            reasons.append(
                f"{len(failed_rows)} weaker proposal(s) failed one or more gates "
                "and were excluded from winning")
        leader_id = _leader_id(list(by_id.keys()))
        return WinnerDecision(
            winner_agent=winner,
            status_label="VERIFIED WINNER",
            eligible=True,
            reasons=reasons,
            checks=check_rows,
            min_score=min_score,
            functional_floor=floor,
            leader_agent=_agent(leader_id),
            leader_score=by_id[leader_id].total if leader_id else 0.0,
        )

    # Not verified: nobody wins. The top-ranked proposal is reported only
    # as an unverified leader so the UI can show how close it came.
    overall = list(by_id.keys())
    leader_id = _leader_id(overall) if overall else None
    reasons: list[str] = []
    if total_executed == 0:
        reasons.append(
            "no test was ever executed — there is no evidence to verify against "
            "(spec-only run; every test is NOT TESTED)")
    crit_blocked = [pid for pid, n in crit_by_pid.items() if n > 0]
    if crit_blocked:
        reasons.append(
            f"{len(crit_blocked)} proposal(s) blocked by unresolved CRITICAL "
            "challenge(s) against them")
    if overall:
        for row in check_rows:
            failed_names = [k for k, v in row["checks"].items() if not v]
            if not failed_names:
                continue
            friendly = ", ".join(dict(checks_meta).get(k, k) for k in failed_names)
            who = agent_by_proposal.get(row["proposal_id"], row["proposal_id"])
            reasons.append(f"{who} blocked: {friendly}")
    if not reasons:
        reasons.append("no evidence available")
    return WinnerDecision(
        winner_agent=None,
        status_label="NO VERIFIED WINNER",
        eligible=False,
        reasons=reasons,
        checks=check_rows,
        min_score=min_score,
        functional_floor=floor,
        leader_agent=_agent(leader_id),
        leader_score=by_id[leader_id].total if leader_id else 0.0,
    )
