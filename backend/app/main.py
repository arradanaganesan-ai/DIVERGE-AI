import hashlib
import json
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends, HTTPException, Query, BackgroundTasks, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session, selectinload
from sqlalchemy import select, desc

from app.database import engine, Base, get_db, SessionLocal
from app.models import (
    AnalysisRun, Proposal, Challenge, TestCase, TestExecution, DecisionEvent,
    APIConfiguration, Project,
)
from app.schemas import (
    ProblemSubmissionRequest, HumanOverrideRequest, APIConfigUpdate,
    AnalysisRunDetail, ProposalResponse, ChallengeResponse, TestCaseResponse,
    TestExecutionResponse, DecisionEventResponse,
)
from app.services.orchestrator import (
    OrchestrationEngine, run_pipeline, ANALYSIS_EVENT_TYPES,
    compute_run_fingerprint,
)
from app.services.agents import AGENT_PERSONAS
from app.services.events import hub
from app.services.secrets_store import save_api_key, load_api_key, mask_key
from app.services.scoring import normalize_config, weighted_total
from app.services.packs import classify
from app import blind

logger = logging.getLogger("diverge.api")

RUN_LOAD_OPTIONS = (
    selectinload(AnalysisRun.proposals),
    selectinload(AnalysisRun.challenges),
    selectinload(AnalysisRun.test_cases),
    selectinload(AnalysisRun.decision_events),
)


def _masked_run(run) -> Dict[str, Any]:
    """Serialize an ORM run, applying blind-mode identity masking.

    Non-blind and terminal runs pass through untouched; a blind run that
    has not converged has every persona identity replaced by a stable
    per-run pseudonym (AGENTS A..E) until it finishes.
    """
    data = AnalysisRunDetail.model_validate(run).model_dump()
    return blind.mask_run_dict(data)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield

app = FastAPI(
    title="DIVERGE AI - Multi-Agent Verification Platform",
    description="The definitive evidence-based multi-agent verification system: Diverge. Challenge. Converge.",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _load_run(db: Session, run_id: str) -> AnalysisRun:
    stmt = (
        select(AnalysisRun)
        .where(AnalysisRun.id == run_id)
        .options(*RUN_LOAD_OPTIONS)
    )
    run = db.execute(stmt).scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=404, detail="Analysis run not found")
    return run


@app.get("/api/health")
def health_check():
    return {
        "status": "online",
        "system": "DIVERGE AI Verification Platform",
        "mode": "EVIDENCE_OVER_CONFIDENCE",
        "personas_active": len(AGENT_PERSONAS)
    }


@app.get("/api/agents")
def get_active_agents():
    return list(AGENT_PERSONAS.values())


@app.get("/api/stats")
def get_system_stats(db: Session = Depends(get_db)):
    runs = db.execute(select(AnalysisRun)).scalars().all()
    props = db.execute(select(Proposal)).scalars().all()
    tests = db.execute(select(TestExecution)).scalars().all()

    verified_winners = sum(1 for r in runs if r.winner_status == "VERIFIED WINNER")
    # Never fabricate a baseline: with no proposals the average is 0.
    avg_score = (sum(p.final_evidence_score for p in props) / len(props)) if props else 0.0

    return {
        "total_runs": len(runs),
        "total_agents_activated": len(props),
        "total_solutions_generated": len(props),
        "total_tests_executed": len(tests),
        "verified_winners": verified_winners,
        "average_evidence_score": round(avg_score, 1)
    }


@app.post("/api/runs", response_model=AnalysisRunDetail)
def create_analysis_run(payload: ProblemSubmissionRequest,
                        background_tasks: BackgroundTasks,
                        db: Session = Depends(get_db)):
    run = AnalysisRun(
        problem_title=payload.problem_title,
        problem_description=payload.problem_description,
        domain=payload.domain,
        desired_outcome=payload.desired_outcome,
        constraints=payload.constraints,
        language=payload.language,
        expected_output=payload.expected_output,
        evaluation_weights=payload.evaluation_weights or {},
        blind_mode=payload.blind_mode,
        red_team_enabled=payload.red_team_enabled,
        status="PENDING"
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    orchestrator = OrchestrationEngine(db)
    orchestrator.log_event(
        run.id,
        "PROBLEM_SUBMISSION",
        "PROBLEM_ACCEPTED",
        f"Problem '{run.problem_title}' classified under {run.domain}. "
        f"{len(run.constraints)} constraint(s) recorded. Pipeline queued.",
    )

    # The pipeline runs after the response with its own DB session and
    # streams progress to /api/runs/{id}/ws + polling clients.
    # NOTE: publish_nowait(run_id, event) takes two args while the
    # orchestrator's progress callback receives only the event — bind run.id
    # here or every live frame raises TypeError and WS clients see silence.
    background_tasks.add_task(
        run_pipeline, run.id,
        lambda event: hub.publish_nowait(run.id, event),
    )
    return _masked_run(_load_run(db, run.id))


@app.get("/api/runs", response_model=List[AnalysisRunDetail])
def list_analysis_runs(db: Session = Depends(get_db)):
    stmt = (
        select(AnalysisRun)
        .order_by(desc(AnalysisRun.created_at))
        .options(*RUN_LOAD_OPTIONS)
    )
    runs = db.execute(stmt).scalars().all()
    return [_masked_run(r) for r in runs]


@app.get("/api/runs/{run_id}", response_model=AnalysisRunDetail)
def get_analysis_run(run_id: str, db: Session = Depends(get_db)):
    return _masked_run(_load_run(db, run_id))


@app.get("/api/runs/{run_id}/executions", response_model=List[TestExecutionResponse])
def get_run_executions(run_id: str, db: Session = Depends(get_db)):
    stmt = (
        select(TestExecution)
        .join(Proposal)
        .where(Proposal.run_id == run_id)
    )
    return db.execute(stmt).scalars().all()


@app.get("/api/runs/{run_id}/report")
def get_run_report(run_id: str, db: Session = Depends(get_db)):
    """Full evidence report: winner decision, scoring breakdown, analyses,
    every execution and the complete decision trail."""
    run = _load_run(db, run_id)
    events = list(run.decision_events)
    scoring = next((e for e in events if e.event_type == "SCORING_BREAKDOWN"), None)
    analyses = [
        {
            "event_type": e.event_type,
            "phase": e.phase,
            "summary": e.summary,
            "evidence": e.evidence_payload,
            "timestamp": e.timestamp.isoformat() if e.timestamp else None,
        }
        for e in events if e.event_type in ANALYSIS_EVENT_TYPES
    ]
    executions = db.execute(
        select(TestExecution).join(Proposal).where(Proposal.run_id == run_id)
    ).scalars().all()
    run_data = AnalysisRunDetail.model_validate(run).model_dump()
    identity = blind.identity_map_for(run_data)
    blind.mask_run_dict(run_data)
    if identity:
        for a in analyses:
            m = blind.mask_event_dict(
                {"summary": a["summary"], "evidence_payload": a["evidence"]},
                identity)
            a["summary"] = m.get("summary", a["summary"])
            a["evidence"] = m.get("evidence_payload", a["evidence"])
    return {
        "run": run_data,
        "winner_decision": (scoring.evidence_payload.get("decision")
                            if scoring else None),
        "scoring_breakdown": scoring.evidence_payload if scoring else None,
        "analyses": analyses,
        "executions": [TestExecutionResponse.model_validate(x).model_dump()
                       for x in executions],
        "generated_at": datetime.utcnow().isoformat(),
    }


@app.get("/api/runs/{run_id}/analysis")
def get_run_analysis(run_id: str, db: Session = Depends(get_db)):
    """Structured advanced analyses: risk radar, confidence-vs-evidence,
    disagreement map, counterfactuals, evolution, reproducibility."""
    run = _load_run(db, run_id)
    by_type: Dict[str, Any] = {}
    for e in run.decision_events:
        if e.event_type in ANALYSIS_EVENT_TYPES:
            by_type[e.event_type] = {
                "summary": e.summary,
                "evidence": e.evidence_payload,
                "timestamp": e.timestamp.isoformat() if e.timestamp else None,
            }
    # Blind mode: withhold persona identity until the run converges.
    run_data = AnalysisRunDetail.model_validate(run).model_dump()
    identity = blind.identity_map_for(run_data)
    if identity:
        for key, entry in by_type.items():
            m = blind.mask_event_dict(
                {"summary": entry["summary"],
                 "evidence_payload": entry["evidence"]}, identity)
            entry["summary"] = m.get("summary", entry["summary"])
            entry["evidence"] = m.get("evidence_payload", entry["evidence"])
    return {
        "run_id": run_id,
        "event_count": len(by_type),
        "analyses": by_type,
    }


@app.post("/api/runs/{run_id}/replay")
def replay_run(run_id: str, db: Session = Depends(get_db)):
    """Replay the recorded decision trail and verify the run fingerprint.

    Returns every DecisionEvent in order plus a reproducibility check:
    the fingerprint is recomputed from the current run state and compared
    with the value recorded at convergence."""
    run = _load_run(db, run_id)
    events = sorted(run.decision_events, key=lambda e: (e.timestamp or datetime.utcnow()))
    stored = next((e.evidence_payload.get("fingerprint")
                   for e in events if e.event_type == "REPRODUCIBLE_RUN"), None)
    pack = classify(run.problem_title, run.problem_description, run.constraints or [])
    test_names = [tc.name for tc in run.test_cases]
    current = compute_run_fingerprint(run, pack, list(run.proposals), test_names)
    run_data = AnalysisRunDetail.model_validate(run).model_dump()
    identity = blind.identity_map_for(run_data)
    replay_events = [
        {
            "phase": e.phase,
            "event_type": e.event_type,
            "summary": e.summary,
            "evidence": e.evidence_payload,
            "timestamp": e.timestamp.isoformat() if e.timestamp else None,
        }
        for e in events
    ]
    if identity:
        replay_events = [
            blind.mask_event_dict(ev, identity) for ev in replay_events
        ]
    return {
        "run_id": run_id,
        "replayed_count": len(events),
        "events": replay_events,
        "fingerprint": {
            "stored": stored,
            "recomputed": current,
            "matches": bool(stored) and stored == current,
        },
    }


@app.post("/api/runs/{run_id}/override", response_model=AnalysisRunDetail)
def apply_human_override(run_id: str, payload: HumanOverrideRequest,
                         db: Session = Depends(get_db)):
    run = _load_run(db, run_id)

    old_winner = run.winner_agent_id
    old_scores = {p.agent_id: p.final_evidence_score for p in run.proposals}

    if payload.custom_weights:
        # Reweighting goes through the same scoring code path as the
        # engine; it recombines the *stored* evidence metrics only.
        run.evaluation_weights = dict(payload.custom_weights)
        for p in run.proposals:
            metrics = {
                "functional_correctness": p.functional_correctness,
                "coverage": p.test_coverage,
                "performance": p.performance_score,
                "reliability": p.reliability_score,
                "security": p.security_risk_score,
                "maintainability": p.maintainability_score,
            }
            p.final_evidence_score = round(
                weighted_total(metrics, payload.custom_weights), 1)
        db.commit()

    if payload.new_winner_id:
        known = any(p.agent_id == payload.new_winner_id for p in run.proposals)
        if not known:
            raise HTTPException(status_code=400,
                                detail="new_winner_id is not a proposal of this run")
        for p in run.proposals:
            p.is_winner = (p.agent_id == payload.new_winner_id)
        run.winner_agent_id = payload.new_winner_id
        run.winner_status = "HUMAN OVERRIDDEN WINNER"
        run.winner_reason = (
            f"Human decision supervisor overridden from {old_winner} to "
            f"{payload.new_winner_id}. Reason: {payload.override_reason} "
            "(evidence scores unchanged by the override itself).")

    orchestrator = OrchestrationEngine(db)
    orchestrator.log_event(
        run.id,
        "OVERRIDE",
        "HUMAN_SUPERVISOR_ACTION",
        f"Human operator action. Replaced '{old_winner}' with "
        f"'{payload.new_winner_id}'. Justification: {payload.override_reason}",
        {"new_winner": payload.new_winner_id, "reason": payload.override_reason,
         "custom_weights": payload.custom_weights or None,
         "scores_before": old_scores,
         "scores_after": {p.agent_id: p.final_evidence_score
                          for p in run.proposals}},
    )

    db.commit()
    db.refresh(run)
    return _masked_run(_load_run(db, run_id))


@app.get("/api/settings/config")
def get_api_config(db: Session = Depends(get_db)):
    stmt = select(APIConfiguration).where(APIConfiguration.id == "default")
    config = db.execute(stmt).scalar_one_or_none()
    if not config:
        config = APIConfiguration(
            id="default",
            provider_name="Demo Mode (Deterministic)",
            model_name="diverge-deterministic-v1",
            api_key_masked="",
            endpoint_url="",
            is_demo_mode=True
        )
        db.add(config)
        db.commit()
        db.refresh(config)
    # The real key never leaves the server: only a mask + a boolean.
    key_available = bool(load_api_key())
    return {
        "provider_name": config.provider_name,
        "model_name": config.model_name,
        "is_demo_mode": config.is_demo_mode,
        "endpoint_url": config.endpoint_url,
        "api_key_configured": key_available,
        "api_key_masked": config.api_key_masked or (mask_key(load_api_key()) if key_available else ""),
    }


@app.post("/api/settings/config")
def update_api_config(payload: APIConfigUpdate, db: Session = Depends(get_db)):
    stmt = select(APIConfiguration).where(APIConfiguration.id == "default")
    config = db.execute(stmt).scalar_one_or_none()
    if not config:
        config = APIConfiguration(id="default")
        db.add(config)

    config.provider_name = payload.provider_name
    config.model_name = payload.model_name
    config.is_demo_mode = payload.is_demo_mode
    if payload.endpoint_url is not None:
        config.endpoint_url = payload.endpoint_url
    if payload.api_key:
        # Real key -> server-side secret store; DB keeps only the mask.
        save_api_key(payload.api_key)
        config.api_key_masked = mask_key(payload.api_key)
    elif payload.api_key is not None and payload.api_key == "":
        config.api_key_masked = ""

    db.commit()
    return {"status": "success",
            "message": "API configuration updated. Key stored server-side only.",
            "api_key_masked": config.api_key_masked,
            "api_key_configured": bool(load_api_key())}


@app.websocket("/api/runs/{run_id}/ws")
async def run_progress_websocket(websocket: WebSocket, run_id: str):
    """Live progress stream: DB replay first, then live events, then a
    terminal `complete` message. Safe to reconnect at any time."""
    await websocket.accept()

    # Subscribe BEFORE reading the DB so no terminal event can slip past.
    queue = await hub.subscribe(run_id)
    db = SessionLocal()
    try:
        events = db.execute(
            select(DecisionEvent)
            .where(DecisionEvent.run_id == run_id)
            .order_by(DecisionEvent.timestamp, DecisionEvent.id)
        ).scalars().all()
        run = db.execute(
            select(AnalysisRun).where(AnalysisRun.id == run_id)
        ).scalar_one_or_none()
        status = run.status if run else "MISSING"
        winner_status = run.winner_status if run else None
        winner_agent = run.winner_agent_id if run else None
        # Blind mode: identity map for masking while the run is in flight.
        proposals = db.execute(
            select(Proposal).where(Proposal.run_id == run_id)
        ).scalars().all()
        identity = blind.identity_map_for({
            "status": status,
            "blind_mode": bool(run.blind_mode) if run else False,
            "proposals": [{"agent_id": p.agent_id} for p in proposals],
        }) if run else {}
    finally:
        db.close()

    try:
        replay_events = [
            {
                "phase": e.phase,
                "event_type": e.event_type,
                "summary": e.summary,
                "evidence": e.evidence_payload,
                "timestamp": e.timestamp.isoformat() if e.timestamp else None,
            }
            for e in events
        ]
        if identity:
            replay_events = [
                blind.mask_event_dict(ev, identity) for ev in replay_events
            ]
        await websocket.send_json({
            "type": "replay",
            "run_id": run_id,
            "status": status,
            "events": replay_events,
        })
        if status in ("CONVERGED", "FAILED", "MISSING"):
            await websocket.send_json({
                "type": "complete",
                "run_id": run_id,
                "status": status,
                "winner_status": winner_status,
                "winner_agent": winner_agent,
            })
            await websocket.close()
            return
        while True:
            event = await queue.get()
            if identity:
                # Withhold persona identity from live frames until the
                # run reaches a terminal state (reveal happens in
                # `complete`, which carries the real winner id).
                if event.get("type") == "decision_event":
                    event = blind.mask_event_dict(event, identity)
                elif event.get("type") == "progress" and event.get("message"):
                    event = {**event,
                             "message": blind.mask_text(event["message"],
                                                        identity)}
            await websocket.send_json(event)
            if event.get("type") == "complete":
                break
    except WebSocketDisconnect:
        pass
    except Exception:  # pragma: no cover - client vanished mid-send
        logger.debug("websocket closed unexpectedly for run %s", run_id)
    finally:
        await hub.unsubscribe(run_id, queue)
        try:
            await websocket.close()
        except Exception:  # pragma: no cover
            pass
