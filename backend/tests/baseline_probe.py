"""Baseline probe: submit the competition E2E problem and dump what the current
implementation actually produces. Used to document pre-existing gaps."""
import json
from app.database import SessionLocal, engine, Base
from app.models import AnalysisRun
from app.services.orchestrator import OrchestrationEngine

Base.metadata.create_all(bind=engine)
db = SessionLocal()
try:
    run = AnalysisRun(
        problem_title="Design an API that handles concurrent requests while preventing duplicate transactions",
        problem_description=(
            "Design an API that handles concurrent requests while preventing duplicate transactions. "
            "Multiple threads may submit the same transaction id at the same time; exactly one submission "
            "may be accepted and the rest must be rejected as duplicates."
        ),
        domain="Software Engineering",
        constraints=["Exactly one acceptance per transaction id", "Thread safe", "Reject duplicates"],
        language="python",
        status="PENDING",
    )
    db.add(run)
    db.commit()

    orch = OrchestrationEngine(db)
    proposals = orch.generate_proposals(run)
    challenges = orch.execute_challenges(run, proposals)
    executions = orch.execute_verification(run, proposals)

    print("=== PROPOSAL TITLES ===")
    for p in proposals:
        print(f"- {p.agent_id}: {p.title}")
        print(f"  first line of code: {(p.code_implementation or '').strip().splitlines()[0][:90]}")
    print("=== TEST CASES ===")
    for tc in run.test_cases:
        print(f"- {tc.name} | expected={tc.expected_output}")
    print("=== EXECUTION SUMMARY ===")
    for p in proposals:
        print(f"- {p.agent_id}: pass_rate={p.test_pass_rate} score={p.final_evidence_score}")
    print("=== WINNER ===")
    print(run.winner_status, "|", run.winner_agent_id)
    print("=== CHALLENGES ===", len(challenges))
finally:
    db.close()
