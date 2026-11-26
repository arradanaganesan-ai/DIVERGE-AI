"""SPEC-ONLY fallback: an unrelated problem must never fabricate evidence.

The platform classifies problems into challenge packs.  A problem that
matches no pack falls back to `generic_design`, which produces spec-only
proposals (no invented code), zero challenges, and every test reported
NOT TESTED — ending in NO VERIFIED WINNER.
"""
from app.database import SessionLocal, engine, Base
from app.models import AnalysisRun, Proposal, TestExecution, Challenge
from app.services.orchestrator import OrchestrationEngine
from app.services.packs import classify

UNRELATED = {
    "problem_title": "Plan a marketing strategy for Q4 launches",
    "problem_description": "Outline channels, budget split and KPIs for the "
                           "fourth-quarter product launch campaign.",
    "constraints": ["Budget under $50k", "Must include social channels"],
}


def _db():
    Base.metadata.create_all(bind=engine)
    return SessionLocal()


def test_unrelated_problem_classifies_to_generic_pack():
    pack = classify(UNRELATED["problem_title"],
                    UNRELATED["problem_description"],
                    UNRELATED["constraints"])
    assert pack.key == "generic_design"
    assert pack.requires_thread_safety is False


def test_spec_only_run_reports_not_tested_and_no_verified_winner():
    db = _db()
    try:
        run = AnalysisRun(
            problem_title=UNRELATED["problem_title"],
            problem_description=UNRELATED["problem_description"],
            domain="Marketing",
            constraints=UNRELATED["constraints"],
            language="python",
            status="PENDING",
        )
        db.add(run)
        db.commit()
        db.refresh(run)

        orch = OrchestrationEngine(db)
        proposals = orch.generate_proposals(run)
        challenges = orch.execute_challenges(run, proposals)
        executions = orch.execute_verification(run, proposals)

        # five distinct spec-only proposals, no invented code
        assert len(proposals) == 5
        assert {p.agent_id for p in proposals} == {
            "ARCHITECT", "OPTIMIZER", "CRITIC", "INNOVATOR", "VALIDATOR"}
        assert all(p.code_implementation is None for p in proposals)
        assert len({p.title for p in proposals}) == 5

        # nothing to challenge when there is no code
        assert challenges == []

        # every test honestly NOT TESTED — never a fabricated pass
        assert len(executions) >= 1
        assert all(e.status == "NOT TESTED" for e in executions)
        assert all(e.actual_output is None for e in executions)

        db.refresh(run)
        assert run.status == "CONVERGED"
        assert run.winner_status == "NO VERIFIED WINNER"
        assert run.winner_agent_id is None
        assert run.winner_reason

        # zero pass rate everywhere: NOT TESTED must not count as passed
        for p in proposals:
            assert p.test_pass_rate == 0.0
            assert p.is_winner is False
            assert p.functional_correctness == 0.0

        # the run explains *why* there is no winner
        types = {e.event_type for e in run.decision_events}
        assert "WINNER_DETERMINED" in types
        winner_event = next(e for e in run.decision_events
                            if e.event_type == "WINNER_DETERMINED")
        assert winner_event.evidence_payload["status"] == "NO VERIFIED WINNER"
        assert "no test was ever executed" in winner_event.evidence_payload["reason"]

        # confidence-vs-evidence analysis still produced (function over form)
        assert "CONFIDENCE_VS_EVIDENCE" in types
        assert "REPRODUCIBLE_RUN" in types
        # no proposals were challenged, so no autopsy noise
        assert all(p.autopsy_report is None for p in proposals)
    finally:
        db.close()


def test_spec_only_proposals_still_get_evidence_scores():
    """Scores exist but are derived only from the absence of evidence —
    coverage/functional are 0, performance is the neutral baseline."""
    db = _db()
    try:
        run = AnalysisRun(
            problem_title="Draft a data-retention policy document",
            problem_description="Write a policy for customer data retention "
                                "across EU and US jurisdictions.",
            constraints=["GDPR compliant"],
            language="python",
            status="PENDING",
        )
        db.add(run)
        db.commit()
        db.refresh(run)

        orch = OrchestrationEngine(db)
        proposals = orch.generate_proposals(run)
        orch.execute_challenges(run, proposals)
        orch.execute_verification(run, proposals)

        for p in proposals:
            assert p.test_coverage == 0.0        # nothing executed
            assert p.reliability_score == 0.0    # no reliable evidence
            assert 0.0 <= p.final_evidence_score <= 100.0
        db.refresh(run)
        assert run.winner_status == "NO VERIFIED WINNER"
    finally:
        db.close()
