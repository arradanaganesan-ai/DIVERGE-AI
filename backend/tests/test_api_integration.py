"""API-level integration tests (FastAPI TestClient).

Covers the full HTTP lifecycle: submit problem -> background pipeline ->
converged run -> report / analysis / replay / WebSocket -> human override,
plus stats honesty and API-key masking.
"""
import json
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.secrets_store import load_api_key, clear_api_key

client = TestClient(app)

CONCURRENCY_PROBLEM = {
    "problem_title": "Design an API that handles concurrent requests while "
                     "preventing duplicate transactions",
    "problem_description": (
        "Design an API that handles concurrent requests while preventing "
        "duplicate transactions. Multiple threads may submit the same "
        "transaction id at the same time; exactly one submission may be "
        "accepted and the rest must be rejected as duplicates."),
    "domain": "Software Engineering",
    "constraints": ["Exactly one acceptance per transaction id",
                    "Thread safe", "Reject duplicates"],
    "language": "python",
    "blind_mode": False,
    "red_team_enabled": True,
}


@pytest.fixture(scope="module")
def converged_run():
    resp = client.post("/api/runs", json=CONCURRENCY_PROBLEM)
    assert resp.status_code == 200, resp.text
    run_id = resp.json()["id"]
    # The pipeline runs as a background task; poll until it settles so the
    # test works regardless of when the task executes.
    for _ in range(240):
        state = client.get(f"/api/runs/{run_id}").json()
        if state["status"] in ("CONVERGED", "FAILED"):
            break
        time.sleep(0.5)
    else:
        pytest.fail("pipeline did not converge within 120s")
    return run_id


def test_health_and_agents():
    health = client.get("/api/health").json()
    assert health["status"] == "online"
    assert health["personas_active"] == 5
    assert health["mode"] == "EVIDENCE_OVER_CONFIDENCE"

    agents = client.get("/api/agents").json()
    assert len(agents) == 5
    ids = {a["id"] for a in agents}
    assert ids == {"ARCHITECT", "OPTIMIZER", "CRITIC", "INNOVATOR", "VALIDATOR"}
    # each persona is genuinely distinct
    assert len({a["system_instruction"] for a in agents}) == 5


def test_stats_are_computed_not_fabricated():
    stats = client.get("/api/stats").json()
    runs = client.get("/api/runs").json()
    props = [p for r in runs for p in r["proposals"]]
    if props:
        expected = round(sum(p["final_evidence_score"] for p in props) / len(props), 1)
    else:
        expected = 0.0
    # the average must be derived from real proposal scores (no 88.4 baseline)
    assert stats["average_evidence_score"] == expected
    verified = sum(1 for r in runs if r["winner_status"] == "VERIFIED WINNER")
    assert stats["verified_winners"] == verified


def test_live_progress_callback_is_bound_to_the_run():
    """Regression: the pipeline's progress callback takes ONE argument.

    main.py used to pass ``hub.publish_nowait`` directly, but that method
    needs ``(run_id, event)`` — every live frame raised TypeError inside
    the orchestrator's guarded _push, so WebSocket clients silently got
    only DB replay + the polling fallback and never a live progress line.
    """
    import app.main as main_mod
    from app.database import SessionLocal
    from app.models import AnalysisRun

    captured = {}

    def spy(run_id, progress=None):
        captured["run_id"] = run_id
        captured["progress"] = progress

    original = main_mod.run_pipeline
    main_mod.run_pipeline = spy
    try:
        resp = client.post("/api/runs", json=CONCURRENCY_PROBLEM)
        assert resp.status_code == 200, resp.text
        run_id = resp.json()["id"]
        # TestClient finishes background tasks before returning; poll a
        # little anyway in case the task is scheduled behind the response.
        for _ in range(40):
            if captured:
                break
            time.sleep(0.05)
        assert captured, "background pipeline was never scheduled"
        assert captured["run_id"] == run_id

        progress = captured["progress"]
        assert callable(progress), "pipeline received no progress callback"
        # The exact call shape OrchestrationEngine._push uses. With the
        # unbound publish_nowait this raised TypeError (missing 'event').
        progress({"type": "progress", "stage": "diverge",
                  "message": "wiring check"})
        progress({"type": "complete", "run_id": run_id,
                  "status": "CONVERGED"})
    finally:
        main_mod.run_pipeline = original
        # the spy never ran, so drop the stub run to keep history clean
        db = SessionLocal()
        try:
            run = db.get(AnalysisRun, captured.get("run_id", ""))
            if run is not None:
                db.delete(run)
                db.commit()
        finally:
            db.close()


def test_full_run_through_api(converged_run):
    r = client.get(f"/api/runs/{converged_run}").json()
    assert r["status"] == "CONVERGED"
    assert r["winner_status"] == "VERIFIED WINNER"
    assert r["winner_agent_id"] in ("ARCHITECT", "OPTIMIZER", "VALIDATOR")
    assert r["winner_reason"]

    assert len(r["proposals"]) == 5
    # red team on: 2 standard + 2 hostile demanded challenges
    assert len(r["challenges"]) >= 4
    for ch in r["challenges"]:
        assert ch["challenger_agent_id"] and ch["issue_description"]
        assert ch["severity"] in ("CRITICAL", "MAJOR", "MINOR")
        assert ch["status"] in ("UNRESOLVED", "DISPROVED")
        assert ch["score_penalty"] in (25.0, 12.0, 4.0, 0.0)

    winners = [p for p in r["proposals"] if p["is_winner"]]
    assert len(winners) == 1
    assert winners[0]["agent_id"] == r["winner_agent_id"]
    assert winners[0]["test_pass_rate"] == 100.0
    assert winners[0]["final_evidence_score"] >= 75.0

    # racy proposal can never be verified winner
    critic = next(p for p in r["proposals"] if p["agent_id"] == "CRITIC")
    assert critic["is_winner"] is False
    assert critic["autopsy_report"]

    # blind mode / red team flags round-trip
    assert r["red_team_enabled"] is True
    assert r["blind_mode"] is False


def test_report_endpoint(converged_run):
    rep = client.get(f"/api/runs/{converged_run}/report").json()
    assert rep["run"]["id"] == converged_run
    assert rep["winner_decision"] is not None
    assert rep["winner_decision"]["status_label"] == "VERIFIED WINNER"
    assert rep["winner_decision"]["eligible"] is True
    # confidence must not appear as a winner input
    assert "confidence" not in json.dumps(rep["winner_decision"]["checks"])

    breakdowns = rep["scoring_breakdown"]["breakdowns"]
    assert len(breakdowns) == 5
    for b in breakdowns:
        assert set(b["metrics"]) == {"functional_correctness", "coverage",
                                     "performance", "reliability",
                                     "security", "maintainability"}
        assert 0.0 <= b["total"] <= 100.0

    assert len(rep["analyses"]) >= 8
    assert len(rep["executions"]) >= 15
    assert set(e["status"] for e in rep["executions"]) <= {
        "PASSED", "FAILED", "ERROR", "NOT TESTED"}
    assert rep["generated_at"]


def test_analysis_endpoint(converged_run):
    a = client.get(f"/api/runs/{converged_run}/analysis").json()
    analyses = a["analyses"]
    for key in ("CONFIDENCE_VS_EVIDENCE", "DISAGREEMENT_MAP", "COUNTERFACTUAL",
                "HIDDEN_RISK_RADAR", "SOLUTION_EVOLUTION", "REPRODUCIBLE_RUN",
                "STRESS_TESTING", "SCORING_BREAKDOWN", "FAILURE_AUTOPSY"):
        assert key in analyses, f"missing analysis {key}"

    rows = analyses["CONFIDENCE_VS_EVIDENCE"]["evidence"]["rows"]
    assert len(rows) == 5
    for row in rows:
        assert 0 <= row["subjective_confidence"] <= 100
        assert 0 <= row["evidence_score"] <= 100
        assert "gap" in row

    dm = analyses["DISAGREEMENT_MAP"]["evidence"]
    assert "confidence_rank" in dm and "evidence_rank" in dm
    assert set(dm["confidence_rank"]) == set(dm["evidence_rank"])

    cf = analyses["COUNTERFACTUAL"]["evidence"]
    assert len(cf["scenarios"]) == 3
    for sc in cf["scenarios"]:
        assert sc["winner"] in sc["totals"]
        assert len(sc["totals"]) == 5

    radar = analyses["HIDDEN_RISK_RADAR"]["evidence"]
    assert radar["run"]["risk_level"] in ("LOW", "MEDIUM", "HIGH")

    stress = analyses["STRESS_TESTING"]["evidence"]
    assert stress["rows"], "stress probes must be summarised"


def test_replay_fingerprint(converged_run):
    rp = client.post(f"/api/runs/{converged_run}/replay").json()
    assert rp["replayed_count"] >= 10
    types = [e["event_type"] for e in rp["events"]]
    assert "PROBLEM_ACCEPTED" in types
    assert "WINNER_DETERMINED" in types
    assert types.index("PROBLEM_ACCEPTED") < types.index("WINNER_DETERMINED")
    fp = rp["fingerprint"]
    assert fp["stored"] and len(fp["stored"]) == 64
    assert fp["matches"] is True, (
        f"recomputed fingerprint differs: stored={fp['stored']} "
        f"recomputed={fp['recomputed']}")


def test_websocket_replays_and_completes(converged_run):
    with client.websocket_connect(f"/api/runs/{converged_run}/ws") as ws:
        first = ws.receive_json()
        assert first["type"] == "replay"
        assert first["status"] == "CONVERGED"
        assert len(first["events"]) >= 10
        second = ws.receive_json()
        assert second["type"] == "complete"
        assert second["winner_status"] == "VERIFIED WINNER"
        assert second["winner_agent"] in ("ARCHITECT", "OPTIMIZER", "VALIDATOR")


def test_human_override_reweights_and_decides(converged_run):
    resp = client.post(f"/api/runs/{converged_run}/override", json={
        "override_reason": "Supervisor reviewed the race evidence manually "
                           "and rejected the automated ranking.",
        "new_winner_id": "CRITIC",
        "custom_weights": {"functional_correctness": 100.0,
                           "coverage": 0.0,
                           "performance": 0.0,
                           "reliability": 0.0,
                           "security": 0.0,
                           "maintainability": 0.0},
    })
    assert resp.status_code == 200, resp.text
    r = resp.json()
    assert r["winner_status"] == "HUMAN OVERRIDDEN WINNER"
    assert r["winner_agent_id"] == "CRITIC"
    assert "race evidence" in r["winner_reason"]
    winners = [p for p in r["proposals"] if p["is_winner"]]
    assert len(winners) == 1 and winners[0]["agent_id"] == "CRITIC"

    # custom weights genuinely recombined the stored evidence metrics:
    # functional-only weighting makes every score equal its functional metric
    for p in r["proposals"]:
        assert abs(p["final_evidence_score"] - p["functional_correctness"]) < 0.11

    actions = [e for e in r["decision_events"]
               if e["event_type"] == "HUMAN_SUPERVISOR_ACTION"]
    assert actions
    assert "race evidence" in actions[-1]["summary"]
    payload = actions[-1]["evidence_payload"]
    assert payload["new_winner"] == "CRITIC"
    assert payload["custom_weights"]["functional_correctness"] == 100.0
    assert "scores_before" in payload and "scores_after" in payload


def test_override_rejects_unknown_winner(converged_run):
    resp = client.post(f"/api/runs/{converged_run}/override", json={
        "override_reason": "bogus id",
        "new_winner_id": "NOT_A_REAL_AGENT",
    })
    assert resp.status_code == 400


def test_api_key_never_leaves_the_server():
    raw = "sk-supersecret-XYZ1234567890"
    try:
        resp = client.post("/api/settings/config", json={
            "provider_name": "OpenAI-Compatible",
            "model_name": "gpt-test",
            "api_key": raw,
            "endpoint_url": "https://example.invalid/v1",
            "is_demo_mode": True,
        })
        assert resp.status_code == 200
        assert raw not in resp.text

        got = client.get("/api/settings/config").json()
        assert got["api_key_configured"] is True
        assert got["api_key_masked"]
        assert raw not in json.dumps(got)
        assert got["api_key_masked"] != raw
        assert "..." in got["api_key_masked"]

        # stored server-side (env/file), never in the DB response path
        assert load_api_key() == raw

        # no other endpoint leaks it either
        assert raw not in client.get("/api/health").text
        assert raw not in client.get("/api/stats").text
    finally:
        clear_api_key()
        client.post("/api/settings/config", json={
            "provider_name": "Demo Mode (Deterministic)",
            "model_name": "diverge-deterministic-v1",
            "api_key": "",
            "endpoint_url": "",
            "is_demo_mode": True,
        })
