import pytest
from app.services.sandbox import sandbox
from app.database import SessionLocal, engine, Base
from app.models import AnalysisRun
from app.services.orchestrator import OrchestrationEngine

@pytest.fixture(autouse=True)
def setup_database():
    Base.metadata.create_all(bind=engine)
    yield

def test_secure_sandbox_success():
    code = "def add(a, b):\n    return a + b\n"
    test_setup = "print(add(10, 20))"
    result = sandbox.execute_python_code(code, test_setup, "30")
    assert result["status"] == "PASSED"
    assert result["actual_output"] == "30"

def test_secure_sandbox_timeout():
    code = "import time\ndef hang():\n    time.sleep(4)\n    return 1\n"
    test_setup = "hang()"
    result = sandbox.execute_python_code(code, test_setup, "1")
    assert result["status"] == "FAILED"
    assert "timed out" in result["error_message"]

def test_orchestration_lifecycle():
    db = SessionLocal()
    try:
        run = AnalysisRun(
            problem_title="LRU Cache Engine",
            problem_description="Implement LRU Cache with O(1) performance",
            domain="Software Engineering",
            constraints=["O(1) complexity", "Capacity >= 1"],
            language="python",
            status="PENDING"
        )
        db.add(run)
        db.commit()

        orchestrator = OrchestrationEngine(db)
        proposals = orchestrator.generate_proposals(run)
        assert len(proposals) == 5

        challenges = orchestrator.execute_challenges(run, proposals)
        assert len(challenges) >= 4

        executions = orchestrator.execute_verification(run, proposals)
        assert len(executions) >= 15
        assert run.status == "CONVERGED"
        assert run.winner_agent_id in ["VALIDATOR", "OPTIMIZER", "ARCHITECT"]
        assert run.winner_status == "VERIFIED WINNER"
    finally:
        db.close()
