# DIVERGE AI — API Reference

Base URL: `http://localhost:8000/api` (configurable in the frontend via
`VITE_API_BASE`).

All error responses are standard FastAPI JSON: `{ "detail": "<message>" }`
with status `400` (bad input) or `404` (not found).

---

## System

### `GET /api/health`
```json
{ "status": "online", "system": "DIVERGE AI - Multi-Agent Verification Platform",
  "mode": "EVIDENCE_OVER_CONFIDENCE", "personas_active": 5 }
```

### `GET /api/agents`
Returns the 5 personas (`ARCHITECT`, `OPTIMIZER`, `CRITIC`, `INNOVATOR`,
`VALIDATOR`) with name, title, color, badge, bias and system instruction.

### `GET /api/stats`
```json
{ "total_runs": 7, "total_agents_activated": 35, "total_solutions_generated": 35,
  "total_tests_executed": 214, "verified_winners": 5,
  "average_evidence_score": 84.7 }
```
`average_evidence_score` is computed from stored proposal scores (0.0 when
there are no proposals — never a fabricated baseline).

---

## Runs

### `POST /api/runs` — submit a problem
Request:
```json
{
  "problem_title": "Design an API that handles concurrent requests while preventing duplicate transactions",
  "problem_description": "…",
  "domain": "Software Engineering",
  "constraints": ["Thread safe", "Reject duplicates"],
  "language": "python",
  "blind_mode": false,
  "red_team_enabled": true,
  "evaluation_weights": null
}
```
**Response**: `200` with the run in `PENDING` state. The pipeline runs
afterwards as a background task — follow progress with the WebSocket or by
polling `GET /api/runs/{id}` until `status` is `CONVERGED` (or `FAILED`).

Run statuses: `PENDING → DIVERGING → CHALLENGING → VERIFYING → CONVERGED`
(terminal) or `FAILED` (terminal).

#### Blind mode (identity masking)
When a run is submitted with `blind_mode: true`, **every API response for
that run masks agent identity until the run reaches a terminal state**:

- `proposals[].agent_id` → `AGENT-A` … `AGENT-E` (stable per-run
  pseudonyms), `agent_name` → `AGENT A`, `agent_persona` →
  `"Identity sealed during blind evaluation"`.
- `challenges[].challenger_agent_id` and identity-bearing text in
  challenge/autopsy/winner fields and decision events are rewritten with
  the same pseudonyms.
- The response carries `"blind_masked": true` while sealed; it flips to
  `false` and the real identities are revealed once the run is
  `CONVERGED`/`FAILED`.
- WebSocket `replay` and live `decision_event`/`progress` frames are
  masked the same way while the run is in flight; the terminal
  `complete` frame carries the real winner.
- Non-blind runs are never masked. The database always keeps the
  truthful record — masking happens only at serialization time, and
  scoring is identity-blind by construction, so masking can never change
  a score.

### `GET /api/runs`
All runs, newest first, each fully populated (proposals, challenges,
test cases, decision events).

### `GET /api/runs/{id}`
Single run, fully populated. `404` if unknown.

### `GET /api/runs/{id}/executions`
Every `TestExecution` of the run:
```json
{ "id": "…", "proposal_id": "…", "test_case_id": "…",
  "status": "PASSED | FAILED | ERROR | NOT TESTED",
  "actual_output": "…", "execution_time_ms": 12.4,
  "memory_usage_kb": 1024.0, "error_message": null }
```

### `GET /api/runs/{id}/report`
Full evidence report:
```json
{
  "run": { …AnalysisRun… },
  "winner_decision": { "winner_agent": "OPTIMIZER", "status_label": "VERIFIED WINNER",
                       "eligible": true, "reasons": [], "checks": [ … ], … },
  "scoring_breakdown": { "breakdowns": [ … ], "penalties": { … }, "decision": { … } },
  "analyses": [ { "event_type": "CONFIDENCE_VS_EVIDENCE", "evidence": { … } } ],
  "executions": [ … ],
  "generated_at": "2026-11-26T…"
}
```

### `GET /api/runs/{id}/analysis`
Structured advanced analyses keyed by event type:
`CONFIDENCE_VS_EVIDENCE`, `DISAGREEMENT_MAP`, `COUNTERFACTUAL`,
`HIDDEN_RISK_RADAR`, `SOLUTION_EVOLUTION`, `REPRODUCIBLE_RUN`,
`STRESS_TESTING`, `SCORING_BREAKDOWN`, `FAILURE_AUTOPSY`.

### `POST /api/runs/{id}/replay`
Replays the recorded decision trail in chronological order and verifies
reproducibility:
```json
{ "run_id": "…", "replayed_count": 42, "events": [ … ],
  "fingerprint": { "stored": "…64 hex…", "recomputed": "…64 hex…", "matches": true } }
```
`matches: false` honestly means the run state changed since recording.

### `POST /api/runs/{id}/override` — human supervisor decision
```json
{ "new_winner_id": "ARCHITECT",
  "override_reason": "Mandatory justification (recorded in the audit trail).",
  "custom_weights": { "functional_correctness": 100, "coverage": 0,
                      "performance": 0, "reliability": 0,
                      "security": 0, "maintainability": 0 } }
```
* `new_winner_id` must be an agent id of this run → otherwise `400`.
* `custom_weights` (optional) recombines the *stored evidence metrics*
  through the same scoring code path; it changes scores, never the evidence.
* Resulting `winner_status` is `HUMAN OVERRIDDEN WINNER`, and a
  `HUMAN_SUPERVISOR_ACTION` decision event records before/after scores.

### `WS /ws/runs/{id}/ws` → `WS /api/runs/{id}/ws` — live progress
1. First frame: `{ "type": "replay", "status": …, "events": [ … ] }`
   (persisted decision events, chronological).
2. Live frames: `{ "type": "progress", "stage": "verify", "message": … }`
   and `{ "type": "decision_event", "event_type": …, "summary": … }`.
3. Terminal frame: `{ "type": "complete", "status": "CONVERGED",
   "winner_status": "VERIFIED WINNER", "winner_agent": "OPTIMIZER" }`.

Safe to reconnect at any time; use polling as a fallback.

---

## Settings

### `GET /api/settings/config`
```json
{ "provider_name": "Demo Mode (Deterministic)", "model_name": "diverge-deterministic-v1",
  "is_demo_mode": true, "endpoint_url": "",
  "api_key_configured": false, "api_key_masked": "" }
```
The real API key is never included in any response — only a boolean and a
mask such as `"sk-1...abcd"`.

### `POST /api/settings/config`
```json
{ "provider_name": "OpenAI-Compatible", "model_name": "gpt-4o-mini",
  "api_key": "sk-…", "endpoint_url": "https://api.openai.com/v1",
  "is_demo_mode": false }
```
* `api_key` is written to `backend/.secrets/llm_api_key` (git-ignored,
  chmod 600 where supported) or cleared with `""`.
* Set `is_demo_mode: true` to return to deterministic pack-based runs.

---

## Verification semantics

| Test status | Meaning | Counts as executed? | Counts as passed? |
|---|---|---|---|
| `PASSED` | output matched expectation in the sandbox | ✔ | ✔ |
| `FAILED` | executed, output mismatched (incl. timeouts) | ✔ | ✘ |
| `ERROR` | crash / syntax error / `SECURITY_BLOCKED` | ✔ | ✘ |
| `NOT TESTED` | no executable test body (spec-only rubric) | ✘ | ✘ |

Challenge resolution:

| Demanded-test outcome | Challenge status | Penalty |
|---|---|---|
| `PASSED` | `DISPROVED` | 0 |
| `FAILED` / `ERROR` | `UNRESOLVED` | severity penalty (25/12/4) |
| `NOT TESTED` | `UNRESOLVED` | severity penalty (never assumed resolved) |
