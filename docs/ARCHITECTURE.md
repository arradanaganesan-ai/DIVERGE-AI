# DIVERGE AI — Architecture

```
                        ┌─────────────────────────────────────────────┐
   Browser (React 19)   │  FastAPI  (app/main.py)                     │
   ┌────────────────┐   │  ┌───────────────────────────────────────┐  │
   │ 12 views       │◄──┼─►│ REST  /api/runs, /report, /analysis   │  │
   │ WebSocket live │◄──┼─►│ WS    /api/runs/{id}/ws               │  │
   │ R3F / Drei 3D  │   │  └───────────────┬───────────────────────┘  │
   └────────────────┘   │                  │ BackgroundTasks          │
                        │                  ▼                          │
                        │   OrchestrationEngine (services/orchestrator)│
                        │   Phase 1 DIVERGE ─► Phase 2 CHALLENGE       │
                        │        │                  │                  │
                        │        ▼                  ▼                  │
                        │   Challenge Packs    analyzer.py (AST)       │
                        │   (services/packs)   + demanded tests        │
                        │        │                  │                  │
                        │        ▼                  ▼                  │
                        │   Phase 3 VERIFY: sandbox.py                │
                        │   isolated subprocess · -I · allow-list     │
                        │   timeout · scrubbed env · temp workdir     │
                        │        │                                     │
                        │        ▼                                     │
                        │   Phase 4 CONVERGE: scoring.py               │
                        │   evidence-only metrics · hard winner gates  │
                        │        │                                     │
                        │        ▼                                     │
                        │   SQLite (models.py) + DecisionEvent trail   │
                        └─────────────────────────────────────────────┘
```

## The four phases

| Phase | Module(s) | What happens |
|---|---|---|
| **DIVERGE** | `packs/`, `llm.py`, `agents.py` | Problem is classified by keyword into a *challenge pack* (executable problem definition with 5 distinct proposals + a real test suite). If an LLM provider is configured, proposals are generated per-agent in isolated contexts with pack fallback; if nothing matches, the `generic_design` pack produces SPEC-ONLY proposals (no invented code). |
| **CHALLENGE** | `orchestrator.py`, `analyzer.py` | AST analysis of each proposal's *actual source* files challenges (Security / Performance / Scalability / Concurrency / Edge Case / Reliability). Every challenge names the **demanded test** that can confirm or refute it. Red Team mode files a second, hostile-variant challenge per weakness. |
| **VERIFY** | `sandbox.py` | Every test runs in an isolated subprocess. Challenges resolve only from demanded-test outcomes: `PASSED → DISPROVED` (penalty 0), `FAILED/ERROR → UNRESOLVED` (severity penalty), unexecutable → `NOT TESTED` (never assumed resolved). |
| **CONVERGE** | `scoring.py` | Evidence-only metrics (35/20/15/15/10/5) + challenge penalties, then **hard winner gates**. Confidence and agent identity never enter the calculation. |

## Winner rules (hard gates)

A proposal becomes the **VERIFIED WINNER** only if *all* of these hold — otherwise
the run reports **NO VERIFIED WINNER** and names only a top-ranked *unverified*
leader:

1. every planned test was executed (no `NOT TESTED` gaps),
2. zero `FAILED` tests,
3. zero `ERROR` tests,
4. zero `UNRESOLVED CRITICAL` challenges **against that proposal**,
5. total evidence score ≥ `min_score` (default 75),
6. functional correctness ≥ `functional_floor` (default 90).

Run-level gate: if nothing was ever executed (SPEC-ONLY run), no winner is
possible at all.

Challenge penalties: `CRITICAL −25`, `MAJOR −12`, `MINOR −4`, applied to the
target proposal's total while the challenge remains `UNRESOLVED`.

## Security model

1. **Static policy scan before execution** — denied imports (`os`, `sys`,
   `subprocess`, …), denied calls (`eval`, `exec`, `open`, …) and unsafe dunder
   attribute access (`__class__`, `__bases__`, `__subclasses__`, …) block the
   run with `SECURITY_BLOCKED` before a single byte executes.
2. **Isolated subprocess** — user code never runs in the API server process.
3. **`python -I`** — isolated mode: no env vars, no user site, no script dir.
4. **Scrubbed environment** — minimal child env, private temp working dir
   removed after every run.
5. **Wall-clock timeout** — `SANDBOX_TIMEOUT_SECONDS` (default 3.0s);
   timeouts are reported as `FAILED … timed out`, never as passes.
6. **Output truncation** — stdout/stderr capped to prevent floods.
7. **API keys** — stored server-side only (`backend/.secrets/llm_api_key` or
   `DIVERGE_API_KEY`); the database keeps a mask, responses never contain the
   key.

## Live progress model

```
POST /api/runs  ──►  BackgroundTasks.run_pipeline()
                          │  own SQLAlchemy session
                          │  progress callback
                          ▼
                   hub.publish_nowait()  ──►  WS /api/runs/{id}/ws
                          │                      (loop.call_soon_threadsafe)
                          ▼
                   DecisionEvent rows (persisted trail)
                          │
                          ▼
              frontend: WebSocket + 1.5s polling fallback
```

* The WebSocket endpoint **replays persisted `DecisionEvent`s first**, then
  streams live events, then sends a terminal `complete` message — safe to
  reconnect at any time.
* The frontend never depends on a single channel: polling always works.

## Advanced analyses (all computed from real run data)

Stored as `DecisionEvent` JSON (no schema migrations needed):

| Event | Source |
|---|---|
| `CONFIDENCE_VS_EVIDENCE` | proposal `subjective_confidence` vs scored evidence |
| `DISAGREEMENT_MAP` | confidence ranking vs evidence ranking |
| `COUNTERFACTUAL` | same executed evidence, 3 alternative weight sets |
| `HIDDEN_RISK_RADAR` | static findings + unresolved challenges per proposal |
| `SOLUTION_EVOLUTION` | prior runs with the same problem title |
| `REPRODUCIBLE_RUN` | sha256 fingerprint (problem + weights + test names + code hashes) |
| `STRESS_TESTING` | outcomes of stress/hostile probes |
| `FAILURE_AUTOPSY` | per-proposal failing tests + unresolved challenges + remediation |
| `SCORING_BREAKDOWN` | full metric/contribution breakdown + winner decision |
| `BLIND_MODE_ACTIVE` | emitted when `blind_mode=True`; identity is then masked at the API boundary until convergence (see `app/blind.py`) |

## Key files

```
backend/app/
├── main.py                 FastAPI app: REST + WebSocket + background pipeline
├── models.py               SQLAlchemy models (SQLite, create_all — no migrations)
├── schemas.py              Pydantic request/response models
├── blind.py                Blind-mode identity masking at the API boundary
└── services/
    ├── orchestrator.py     The 4-phase engine + decision-event emission
    ├── scoring.py          Evidence-only metrics, weight aliases, winner gates
    ├── analyzer.py         AST analysis, security policy scan, risk radar
    ├── sandbox.py          Isolated subprocess executor
    ├── packs/              Challenge packs (idempotency, lru, two_sum, generic)
    ├── agents.py           The 5 personas (proposal context only)
    ├── llm.py              Optional LLM client (server-side key only)
    ├── events.py           Thread-safe in-process event hub
    └── secrets_store.py    Server-side API key file storage
```
