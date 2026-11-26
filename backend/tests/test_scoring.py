"""Scoring invariants: evidence-only, weight aliases, hard winner gates.

These tests are regression guards against the two classes of bugs the
competition brief calls out explicitly:
  * any per-agent score bias (agent identity must not move a score)
  * confidence / fabricated baselines deciding a winner
"""
import inspect

from app.services import scoring
from app.services.scoring import (
    DEFAULT_FUNCTIONAL_FLOOR,
    DEFAULT_MIN_SCORE,
    DEFAULT_WEIGHTS,
    WEIGHT_ALIASES,
    ProposalEvidence,
    decide_winner,
    normalize_config,
    score_proposals,
    weighted_total,
)


def _exec(statuses):
    return [{"name": f"t{i}", "category": "Functional", "status": s, "error": None}
            for i, s in enumerate(statuses)]


def _all_pass(n=6):
    return _exec(["PASSED"] * n)


# ---------------------------------------------------------------------------
# weight aliases / normalisation
# ---------------------------------------------------------------------------

def test_default_weights_match_brief():
    assert DEFAULT_WEIGHTS == {
        "functional_correctness": 35.0,
        "coverage": 20.0,
        "performance": 15.0,
        "reliability": 15.0,
        "security": 10.0,
        "maintainability": 5.0,
    }
    assert sum(DEFAULT_WEIGHTS.values()) == 100.0
    assert DEFAULT_MIN_SCORE == 75.0
    assert DEFAULT_FUNCTIONAL_FLOOR == 90.0


def test_weight_aliases_are_mapped():
    cfg = normalize_config({"weights": {
        "test_coverage": 20.0,         # alias -> coverage
        "security_and_risk": 10.0,     # alias -> security (percent)
        "functional_correctness": 35.0,
        "performance": 15.0,
        "reliability": 15.0,
        "maintainability": 5.0,
    }})
    # alias keys are consumed, canonical keys exist
    assert "test_coverage" not in cfg["weights"]
    assert "security_and_risk" not in cfg["weights"]
    assert abs(cfg["weights"]["coverage"] - 20.0) < 1e-6
    assert abs(cfg["weights"]["security"] - 10.0) < 1e-6
    assert abs(sum(cfg["weights"].values()) - 100.0) < 1e-6
    for legacy, canonical in WEIGHT_ALIASES.items():
        assert canonical in DEFAULT_WEIGHTS


def test_fraction_and_percent_weights_normalise_to_100():
    frac = normalize_config({"weights": {"functional_correctness": 0.35,
                                         "coverage": 0.20,
                                         "performance": 0.15,
                                         "reliability": 0.15,
                                         "security": 0.10,
                                         "maintainability": 0.05}})
    pct = normalize_config({"weights": {"functional_correctness": 35,
                                        "coverage": 20,
                                        "performance": 15,
                                        "reliability": 15,
                                        "security": 10,
                                        "maintainability": 5}})
    assert abs(sum(frac["weights"].values()) - 100.0) < 1e-6
    for k in DEFAULT_WEIGHTS:
        assert abs(frac["weights"][k] - pct["weights"][k]) < 1e-6
        assert abs(pct["weights"][k] - DEFAULT_WEIGHTS[k]) < 1e-6


def test_flat_config_and_gates_accepted():
    cfg = normalize_config({"functional_correctness": 50, "coverage": 50,
                            "min_score": 60, "functional_floor": 80})
    assert cfg["min_score"] == 60.0
    assert cfg["functional_floor"] == 80.0
    # degenerate all-zero weights fall back to defaults, never to 0/0
    assert normalize_config({"weights": {k: 0 for k in DEFAULT_WEIGHTS}})["weights"] == DEFAULT_WEIGHTS


def test_weighted_total_uses_same_path():
    metrics = {"functional_correctness": 100.0, "coverage": 100.0,
               "performance": 0.0, "reliability": 100.0,
               "security": 100.0, "maintainability": 100.0}
    # defaults: 35 + 20 + 0 + 15 + 10 + 5*1.0 -> 35+20+15+10+5 = 85
    assert abs(weighted_total(metrics, None) - 85.0) < 1e-6
    # alias keys inside a custom weights dict still resolve
    alias = weighted_total(metrics, {"weights": {"test_coverage": 20.0,
                                                 "security_and_risk": 10.0,
                                                 "functional_correctness": 35.0,
                                                 "performance": 15.0,
                                                 "reliability": 15.0,
                                                 "maintainability": 5.0}})
    assert abs(alias - 85.0) < 1e-6


# ---------------------------------------------------------------------------
# no agent-identity bias
# ---------------------------------------------------------------------------

def test_identical_evidence_scores_identically_for_any_agent():
    a = ProposalEvidence(proposal_id="p1", executions=_all_pass(),
                         body_times=[0.001] * 6,
                         maintainability_score=80.0, security_score=90.0,
                         hostile_test_passed=True)
    b = ProposalEvidence(proposal_id="p2", executions=_all_pass(),
                         body_times=[0.001] * 6,
                         maintainability_score=80.0, security_score=90.0,
                         hostile_test_passed=True)
    sa, sb = score_proposals([a, b])
    assert sa.metrics == sb.metrics
    assert abs(sa.total - sb.total) < 1e-9
    assert sa.contributions == sb.contributions


def test_scorer_and_decider_never_take_confidence_or_agent_name():
    for fn in (score_proposals, decide_winner, weighted_total):
        params = inspect.signature(fn).parameters
        assert "confidence" not in params
        assert "agent_id" not in params
        assert "agent_name" not in params
    # ProposalEvidence stores no confidence field at all
    fields = ProposalEvidence.__dataclass_fields__
    assert not any("confidence" in f for f in fields)


def test_winner_comes_from_evidence_not_order():
    slow = ProposalEvidence(proposal_id="slow", executions=_all_pass(),
                            body_times=[0.02] * 6, maintainability_score=70.0)
    fast = ProposalEvidence(proposal_id="fast", executions=_all_pass(),
                            body_times=[0.001] * 6, maintainability_score=70.0)
    # order reversed on purpose
    breakdowns = score_proposals([fast, slow])
    decision = decide_winner(breakdowns, [fast, slow], {}, None,
                             {"slow": "VALIDATOR", "fast": "CRITIC"})
    assert decision.eligible
    # CRITIC (fast evidence) wins even though VALIDATOR is listed first
    assert decision.winner_agent == "CRITIC"
    assert decision.status_label == "VERIFIED WINNER"


# ---------------------------------------------------------------------------
# hard winner gates
# ---------------------------------------------------------------------------

def test_failed_test_blocks_verified_winner():
    good = ProposalEvidence(proposal_id="p_ok", executions=_all_pass(6),
                            body_times=[0.001] * 6)
    bad = ProposalEvidence(proposal_id="p_bad",
                           executions=_exec(["PASSED"] * 5 + ["FAILED"]),
                           body_times=[0.001] * 6)
    breakdowns = score_proposals([good, bad])
    decision = decide_winner(breakdowns, [good, bad], {}, None,
                             {"p_ok": "VALIDATOR", "p_bad": "CRITIC"})
    assert decision.eligible
    assert decision.winner_agent == "VALIDATOR"
    row = next(r for r in decision.checks if r["proposal_id"] == "p_bad")
    assert row["checks"]["zero_failed"] is False
    assert row["passed"] is False


def test_no_verified_winner_when_everything_failed():
    bad1 = ProposalEvidence(proposal_id="p1", executions=_exec(["FAILED"] * 4))
    bad2 = ProposalEvidence(proposal_id="p2", executions=_exec(["ERROR"] * 4))
    breakdowns = score_proposals([bad1, bad2])
    decision = decide_winner(breakdowns, [bad1, bad2], {}, None,
                             {"p1": "A", "p2": "B"})
    assert decision.eligible is False
    assert decision.winner_agent is None
    assert decision.status_label == "NO VERIFIED WINNER"


def test_no_executed_evidence_means_no_winner():
    nt = ProposalEvidence(proposal_id="p1",
                          executions=_exec(["NOT TESTED"] * 4))
    breakdowns = score_proposals([nt])
    decision = decide_winner(breakdowns, [nt], {}, None, {"p1": "A"})
    assert decision.eligible is False
    assert decision.winner_agent is None
    assert decision.status_label == "NO VERIFIED WINNER"
    assert any("no test was ever executed" in r for r in decision.reasons)
    assert decision.leader_agent == "A"  # reported only as top-ranked


def test_unresolved_critical_blocks_only_the_targeted_proposal():
    a = ProposalEvidence(proposal_id="p_a", executions=_all_pass(),
                         body_times=[0.001] * 6)
    b = ProposalEvidence(proposal_id="p_b", executions=_all_pass(),
                         body_times=[0.002] * 6)
    breakdowns = score_proposals([a, b])
    # one unresolved CRITICAL challenge against p_b only
    decision = decide_winner(breakdowns, [a, b], {"p_b": 1}, None,
                             {"p_a": "VALIDATOR", "p_b": "CRITIC"})
    assert decision.eligible
    assert decision.winner_agent == "VALIDATOR"
    row_b = next(r for r in decision.checks if r["proposal_id"] == "p_b")
    assert row_b["checks"]["critical_challenges_resolved"] is False
    row_a = next(r for r in decision.checks if r["proposal_id"] == "p_a")
    assert row_a["checks"]["critical_challenges_resolved"] is True


def test_functional_floor_gate():
    # passes tests but functional metric below the 90 floor is impossible
    # for full pass_rate, so craft partial pass with high total via weights
    ev = ProposalEvidence(proposal_id="p1",
                          executions=_exec(["PASSED"] * 7 + ["FAILED"] * 1),
                          body_times=[0.001] * 8)
    cfg = {"weights": {"functional_correctness": 0.01, "coverage": 0.01,
                       "performance": 0.01, "reliability": 0.01,
                       "security": 0.01, "maintainability": 0.95},
           "functional_floor": 90.0}
    breakdowns = score_proposals([ev], cfg)
    decision = decide_winner(breakdowns, [ev], {}, cfg, {"p1": "A"})
    row = decision.checks[0]
    assert row["checks"]["functional_floor"] is False
    assert decision.eligible is False
    assert decision.winner_agent is None
    assert decision.status_label == "NO VERIFIED WINNER"


def test_min_score_gate_and_leader_reporting():
    ev = ProposalEvidence(proposal_id="p1",
                          executions=_exec(["PASSED"] * 2 + ["FAILED"] * 6),
                          body_times=[0.001] * 8)
    breakdowns = score_proposals([ev])
    decision = decide_winner(breakdowns, [ev], {}, None, {"p1": "A"})
    row = decision.checks[0]
    assert row["checks"]["min_score"] is False or row["checks"]["functional_floor"] is False
    assert decision.eligible is False
    assert decision.winner_agent is None
    # the top-ranked proposal is still reported, explicitly unverified
    assert decision.leader_agent == "A"
    assert decision.leader_score > 0
