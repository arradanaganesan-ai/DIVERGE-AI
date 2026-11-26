"""Blind mode must actually withhold identity until convergence.

Regression guards for the three ways identity can leak: serialized run
responses, decision-event payloads, and live WebSocket frames.  Scoring
itself never uses identity, so masking must never change a number.
"""
import json

from fastapi.testclient import TestClient
from sqlalchemy import select

from app import blind
from app.database import SessionLocal, engine, Base
from app.main import app
from app.models import AnalysisRun, Proposal, DecisionEvent

client = TestClient(app)

PERSONA_NAMES = ["Nexus-Architect", "Aether-Optimizer", "Vigil-Critic",
                 "Hyperion-Innovator", "Aegis-Validator"]
AGENT_IDS = ["ARCHITECT", "OPTIMIZER", "CRITIC", "INNOVATOR", "VALIDATOR"]


def _seed_run(status: str = "VERIFYING", blind_mode: bool = True) -> str:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        run = AnalysisRun(
            problem_title="Blind identity trial",
            problem_description="Verify identities are sealed while in flight.",
            constraints=["no identity leaks"],
            blind_mode=blind_mode,
            status=status,
            winner_status="UNVERIFIED",
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        for i, (aid, name) in enumerate(zip(AGENT_IDS, PERSONA_NAMES)):
            db.add(Proposal(
                run_id=run.id, agent_id=aid, agent_name=name,
                agent_persona=f"persona:{aid}", title=f"Proposal {i}",
                approach="approach",
                final_evidence_score=90.0 - i,
                autopsy_report=(f"Failure Autopsy — {aid}: {name} failed X"
                                if i == 0 else None),
            ))
        db.add(DecisionEvent(
            run_id=run.id, phase="DIVERGENCE", event_type="PROPOSAL_SUBMITTED",
            summary="Nexus-Architect submitted 'Widget' (93% confidence).",
            evidence_payload={"agent_id": "ARCHITECT", "agent_name": "Nexus-Architect"},
        ))
        db.commit()
        return run.id
    finally:
        db.close()


def _cleanup(run_id: str) -> None:
    db = SessionLocal()
    try:
        run = db.execute(
            select(AnalysisRun).where(AnalysisRun.id == run_id)
        ).scalar_one_or_none()
        if run:
            db.delete(run)
            db.commit()
    finally:
        db.close()


def _assert_no_identity(payload_text: str) -> None:
    for name in PERSONA_NAMES:
        assert name not in payload_text, f"persona name {name} leaked"
    for aid in AGENT_IDS:
        assert f'"{aid}"' not in payload_text, f"agent id {aid} leaked"


# ---------------------------------------------------------------------------
# unit: the masking helper
# ---------------------------------------------------------------------------

def test_mask_run_dict_seals_and_flags():
    run = {
        "status": "VERIFYING", "blind_mode": True,
        "winner_agent_id": None, "winner_reason": None,
        "proposals": [
            {"agent_id": "ARCHITECT", "agent_name": "Nexus-Architect",
             "agent_persona": "x", "final_evidence_score": 91.0,
             "autopsy_report": "Failure Autopsy — CRITIC: Vigil-Critic broke"},
            {"agent_id": "CRITIC", "agent_name": "Vigil-Critic",
             "agent_persona": "y", "final_evidence_score": 44.0},
        ],
        "challenges": [{"challenger_agent_id": "VALIDATOR",
                        "issue_description": "x",
                        "supporting_argument": "Aegis-Validator says no"}],
        "decision_events": [
            {"summary": "Nexus-Architect submitted 'W'.",
             "evidence_payload": {"agent": "ARCHITECT"}}],
    }
    masked = blind.mask_run_dict(run)
    assert masked["blind_masked"] is True
    assert masked["proposals"][0]["agent_id"] == "AGENT-A"
    assert masked["proposals"][0]["agent_name"] == "AGENT A"
    assert masked["proposals"][1]["agent_id"] == "AGENT-B"
    # scores survive untouched — masking is display-only
    assert masked["proposals"][0]["final_evidence_score"] == 91.0
    assert "CRITIC" not in masked["proposals"][0]["autopsy_report"]
    assert masked["challenges"][0]["challenger_agent_id"] == "AGENT-E"
    assert "Aegis-Validator" not in masked["challenges"][0]["supporting_argument"]
    assert "Nexus-Architect" not in masked["decision_events"][0]["summary"]
    assert masked["decision_events"][0]["evidence_payload"]["agent"] == "AGENT-A"
    # full text must be clean
    assert "Nexus-Architect" not in json.dumps(masked)


def test_mask_is_noop_for_terminal_or_non_blind():
    terminal = {"status": "CONVERGED", "blind_mode": True,
                "proposals": [{"agent_id": "ARCHITECT",
                               "agent_name": "Nexus-Architect"}]}
    assert blind.mask_run_dict(terminal)["proposals"][0]["agent_id"] == "ARCHITECT"
    assert "blind_masked" not in terminal

    in_flight = {"status": "VERIFYING", "blind_mode": False,
                 "proposals": [{"agent_id": "ARCHITECT",
                                "agent_name": "Nexus-Architect"}]}
    assert blind.mask_run_dict(in_flight)["proposals"][0]["agent_id"] == "ARCHITECT"
    assert "blind_masked" not in in_flight


# ---------------------------------------------------------------------------
# API: masked while in flight, revealed at convergence
# ---------------------------------------------------------------------------

def test_api_masks_blind_run_until_convergence():
    run_id = _seed_run(status="VERIFYING", blind_mode=True)
    try:
        res = client.get(f"/api/runs/{run_id}")
        assert res.status_code == 200
        body = res.text
        _assert_no_identity(body)
        data = res.json()
        assert data["blind_masked"] is True
        assert data["proposals"][0]["agent_id"] == "AGENT-A"
        assert data["proposals"][0]["agent_persona"].startswith("Identity sealed")
        assert data["proposals"][0]["final_evidence_score"] == 90.0

        # same run, once converged: identities are revealed
        db = SessionLocal()
        try:
            run = db.execute(
                select(AnalysisRun).where(AnalysisRun.id == run_id)
            ).scalar_one()
            run.status = "CONVERGED"
            run.winner_status = "VERIFIED WINNER"
            run.winner_agent_id = "ARCHITECT"
            db.commit()
        finally:
            db.close()

        res2 = client.get(f"/api/runs/{run_id}")
        data2 = res2.json()
        assert data2["blind_masked"] is False
        assert data2["proposals"][0]["agent_id"] == "ARCHITECT"
        assert data2["proposals"][0]["agent_name"] == "Nexus-Architect"
        assert data2["winner_agent_id"] == "ARCHITECT"
    finally:
        _cleanup(run_id)


def test_api_never_masks_non_blind_runs():
    run_id = _seed_run(status="VERIFYING", blind_mode=False)
    try:
        res = client.get(f"/api/runs/{run_id}")
        data = res.json()
        assert data["blind_masked"] is False
        assert data["proposals"][0]["agent_name"] == "Nexus-Architect"
        # decision event keeps its truthful summary
        summaries = [e["summary"] for e in data["decision_events"]]
        assert any("Nexus-Architect" in s for s in summaries)
    finally:
        _cleanup(run_id)


def test_list_endpoint_masks_only_blind_inflight_runs():
    blind_id = _seed_run(status="CHALLENGING", blind_mode=True)
    open_id = _seed_run(status="VERIFYING", blind_mode=False)
    try:
        res = client.get("/api/runs")
        assert res.status_code == 200
        runs = {r["id"]: r for r in res.json()}
        blind_run = runs[blind_id]
        assert blind_run["blind_masked"] is True
        assert blind_run["proposals"][0]["agent_id"] == "AGENT-A"
        open_run = runs[open_id]
        assert open_run["blind_masked"] is False
        assert open_run["proposals"][0]["agent_id"] == "ARCHITECT"
    finally:
        _cleanup(blind_id)
        _cleanup(open_id)


def test_websocket_replay_masks_identities_while_blind():
    run_id = _seed_run(status="VERIFYING", blind_mode=True)
    try:
        with client.websocket_connect(f"/api/runs/{run_id}/ws") as ws:
            first = ws.receive_json()
            assert first["type"] == "replay"
            payload = json.dumps(first)
            _assert_no_identity(payload)
            assert "AGENT-A" in payload
            assert first["status"] == "VERIFYING"
    finally:
        _cleanup(run_id)


def test_websocket_replay_reveals_identities_for_terminal_runs():
    run_id = _seed_run(status="CONVERGED", blind_mode=True)
    try:
        with client.websocket_connect(f"/api/runs/{run_id}/ws") as ws:
            first = ws.receive_json()
            assert first["type"] == "replay"
            payload = json.dumps(first)
            assert "Nexus-Architect" in payload
    finally:
        _cleanup(run_id)
