"""End-to-end verification of the competition E2E problem:

  "Design an API that handles concurrent requests while preventing
   duplicate transactions"

This asserts *backend behaviour*, not UI messages: the race probe must
actually catch the racy proposal, demanded tests must resolve challenges
from execution outcomes, and only a proposal that passed every gate may
be declared VERIFIED WINNER.
"""
import hashlib
from collections import Counter

from app.database import SessionLocal, engine, Base
from app.models import AnalysisRun, Proposal, Challenge, TestExecution, TestCase
from app.services.analyzer import analyze_code
from app.services.orchestrator import OrchestrationEngine
from app.services.packs import classify
from sqlalchemy import select

PROBLEM = {
    "problem_title": "Design an API that handles concurrent requests while "
                     "preventing duplicate transactions",
    "problem_description": (
        "Design an API that handles concurrent requests while preventing "
        "duplicate transactions. Multiple threads may submit the same "
        "transaction id at the same time; exactly one submission may be "
        "accepted and the rest must be rejected as duplicates."),
    "constraints": ["Exactly one acceptance per transaction id",
                    "Thread safe", "Reject duplicates"],
}


def _db():
    Base.metadata.create_all(bind=engine)
    return SessionLocal()


def test_required_problem_classifies_to_concurrency_pack():
    pack = classify(PROBLEM["problem_title"], PROBLEM["problem_description"],
                    PROBLEM["constraints"])
    assert pack.key == "idempotent_transactions"
    assert pack.requires_thread_safety is True


def test_analyzer_catches_the_race_and_respects_lock_guards():
    pack = classify(PROBLEM["problem_title"], PROBLEM["problem_description"],
                    PROBLEM["constraints"])
    by_agent = {pp.agent_id: analyze_code(
        pp.code, concurrency_required=pack.requires_thread_safety)
        for pp in pack.proposals("t", "d", [])}

    # the racy check-then-act proposal is flagged CRITICAL
    crit = [(f.category, f.severity) for f in by_agent["CRITIC"]]
    assert ("Concurrency", "CRITICAL") in crit

    # lock-guarded proposals are NOT falsely flagged
    for agent in ("ARCHITECT", "OPTIMIZER", "VALIDATOR"):
        assert not [f for f in by_agent[agent] if f.category == "Concurrency"], \
            f"{agent} is lock-guarded and must not get a Concurrency finding"

    # list-membership dedupe is a real Performance finding on INNOVATOR
    assert any(f.category == "Performance" for f in by_agent["INNOVATOR"])


def test_full_pipeline_e2e_concurrency_problem():
    db = _db()
    try:
        run = AnalysisRun(
            problem_title=PROBLEM["problem_title"],
            problem_description=PROBLEM["problem_description"],
            domain="Software Engineering",
            constraints=PROBLEM["constraints"],
            language="python",
            status="PENDING",
            red_team_enabled=True,
        )
        db.add(run)
        db.commit()
        db.refresh(run)

        orch = OrchestrationEngine(db)
        proposals = orch.generate_proposals(run)
        challenges = orch.execute_challenges(run, proposals)
        executions = orch.execute_verification(run, proposals)

        # ---- proposals: five, distinct, executable -----------------------
        assert len(proposals) == 5
        assert all(p.code_implementation for p in proposals)
        hashes = {hashlib.sha256(p.code_implementation.encode()).hexdigest()
                  for p in proposals}
        assert len(hashes) == 5, "proposals must be genuinely distinct"

        # ---- challenges: real structure, from real analysis --------------
        assert len(challenges) >= 2
        valid_sev = {"CRITICAL", "MAJOR", "MINOR"}
        valid_status = {"UNRESOLVED", "DISPROVED"}
        for ch in challenges:
            assert ch.challenger_agent_id
            assert ch.target_proposal_id in {p.id for p in proposals}
            assert ch.challenger_agent_id != next(
                p.agent_id for p in proposals if p.id == ch.target_proposal_id), \
                "a proposal may not challenge itself"
            assert ch.severity in valid_sev
            assert ch.issue_description
            assert ch.supporting_argument
            assert "[demanded test:" in ch.test_required
            assert ch.status in valid_status
            assert ch.score_penalty in (25.0, 12.0, 4.0, 0.0)

        # red team mode filed hostile re-tests as well
        assert any(c.challenger_agent_id == "RED_TEAM" for c in challenges)

        # ---- demanded probes actually executed and caught the race -------
        race_rows = db.execute(
            select(TestExecution).join(TestCase, TestExecution.test_case_id == TestCase.id)
            .join(Proposal, TestExecution.proposal_id == Proposal.id)
            .where(TestCase.name.like("%barrier race%"),
                   Proposal.agent_id == "CRITIC")
        ).scalars().all()
        assert race_rows, "the racy proposal must run the race demanded test"
        assert race_rows[0].status == "FAILED", \
            f"race probe must FAIL for CRITIC, got {race_rows[0].status}"
        accepted = int((race_rows[0].actual_output or "0/0").split("/")[0])
        assert accepted > 1, "the race must actually reproduce multiple accepts"

        # the CRITIC's Concurrency challenge stays UNRESOLVED (reproduced)
        crit = next(c for c in challenges
                    if c.category == "Concurrency"
                    and next(p for p in proposals
                             if p.id == c.target_proposal_id).agent_id == "CRITIC")
        assert crit.status == "UNRESOLVED"
        assert crit.score_penalty == 25.0
        assert crit.response_from_owner and "reproduced" in crit.response_from_owner

        # ---- verification state -----------------------------------------
        assert len(executions) >= 15
        assert run.status == "CONVERGED"
        assert run.winner_status in ("VERIFIED WINNER", "NO VERIFIED WINNER")

        by_agent = {p.agent_id: p for p in proposals}
        if run.winner_status == "VERIFIED WINNER":
            winner = by_agent[run.winner_agent_id]
            # winner gates: every demanded test passed for the winner,
            # no unresolved CRITICAL challenge against it
            assert winner.test_pass_rate == 100.0
            winner_challenges = [c for c in challenges
                                 if c.target_proposal_id == winner.id]
            assert all(c.status != "UNRESOLVED" or c.severity != "CRITICAL"
                       for c in winner_challenges)
            assert winner.is_winner is True
            # losers are never marked winners
            for p in proposals:
                if p.agent_id != run.winner_agent_id:
                    assert p.is_winner is False
        else:
            assert run.winner_agent_id is None

        # the racy proposal can never be the verified winner
        if run.winner_status == "VERIFIED WINNER":
            assert run.winner_agent_id != "CRITIC"
            assert by_agent["CRITIC"].is_winner is False

        # failure autopsy exists for the proposal that failed evidence
        assert by_agent["CRITIC"].autopsy_report
        assert "UNRESOLVED" in by_agent["CRITIC"].autopsy_report or \
            "FAILED" in by_agent["CRITIC"].autopsy_report

        # every test execution carries one of the four honest statuses
        statuses = Counter(e.status for e in executions)
        assert set(statuses) <= {"PASSED", "FAILED", "ERROR", "NOT TESTED"}
        assert statuses["PASSED"] >= 15

        # ---- decision trail: every advanced analysis present --------------
        types = {e.event_type for e in run.decision_events}
        for required in ("PACK_SELECTED", "PROPOSAL_SUBMITTED", "CHALLENGE_FILED",
                         "SCORING_BREAKDOWN", "WINNER_DETERMINED",
                         "CONFIDENCE_VS_EVIDENCE", "DISAGREEMENT_MAP",
                         "COUNTERFACTUAL", "HIDDEN_RISK_RADAR",
                         "SOLUTION_EVOLUTION", "REPRODUCIBLE_RUN",
                         "STRESS_TESTING", "RED_TEAM_PASS"):
            assert required in types, f"missing decision event {required}"

        # the recorded fingerprint is a real sha256 hex digest
        fp_event = next(e for e in run.decision_events
                        if e.event_type == "REPRODUCIBLE_RUN")
        fingerprint = fp_event.evidence_payload["fingerprint"]
        assert len(fingerprint) == 64
        int(fingerprint, 16)
    finally:
        db.close()
