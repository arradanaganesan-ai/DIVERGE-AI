# DIVERGE AI — Next-Generation Multi-Agent Verification Platform

> **DIVERGE. CHALLENGE. CONVERGE.**
> One Problem. Many Minds. One Verified Winner.

DIVERGE AI is a production-quality, multi-agent AI research and decision intelligence web platform. Instead of trusting a single AI model's unverified assertion, DIVERGE AI takes one problem, generates multiple independent proposals, pits agent personas against each other in an adversarial challenge room, executes real tests in a secure subprocess sandbox, measures empirical evidence, and determines the strongest verified solution based on evidence, not confidence.

---

## Key Features

1. **Phase 1: Divergence (Independent Proposals)**
   - 5 Distinct AI Personas:
     - `Nexus-Architect` (Scalability, modularity, enterprise boundaries)
     - `Aether-Optimizer` (Extreme algorithmic efficiency, C-extensions, O(1))
     - `Vigil-Critic` (Adversarial code auditor, exposes hidden scans)
     - `Hyperion-Innovator` (Novel paradigms, expressive architectures)
     - `Aegis-Validator` (Rigorous mathematical contracts, state invariants)
   - Zero-cross exposure isolation guarantees.

2. **Phase 2: Challenge & Debate Room**
   - Automated cross-examination flagging quadratic barriers, security holes, and false assumptions.
   - Severity tiers (`CRITICAL`, `MAJOR`, `MINOR`) with empirical test demands and owner defenses.

3. **Phase 3: Subprocess Sandbox Verification Lab**
   - True isolated Python subprocess execution with wall-clock timeout protection (never runs untrusted code in the application server process).
   - Real test execution measuring wall-clock latency, pass rate, memory, and runtime errors.
   - Statuses: `PASSED`, `FAILED`, `ERROR`, `NOT TESTED`.

4. **Multi-Dimensional Evidence Scoring Engine**
   - Functional Correctness (35%), Test Coverage (20%), Performance (15%), Reliability (15%), Security & Risk (10%), Maintainability (5%).
   - Confidence vs. Evidence Meter comparing subjective model confidence with measured facts.

5. **Hard Winner Gates — NO VERIFIED WINNER is a real outcome**
   - A proposal wins only if every planned test executed, zero `FAILED`, zero `ERROR`, zero unresolved `CRITICAL` challenges **against it**, total ≥ 75 and functional ≥ 90.
   - Confidence never enters the calculation; when gates are unmet the platform reports `NO VERIFIED WINNER` and names only a top-ranked *unverified* leader.

6. **Twelve advanced analyses driven by real run data**
   - Stress testing, blind mode, confidence-vs-evidence, failure autopsy, counterfactual re-scoring, Red Team pass, human override, solution evolution, reproducible-run fingerprint, replayable decision trail, disagreement map, hidden-risk radar.

7. **Cinematic Winner Reveal & Human Override**
   - Metallic gold celebration for verified winners; an honest inconclusive banner otherwise.
   - Supervisor Console to override conclusions with mandatory audit justification (recorded as a `HUMAN_SUPERVISOR_ACTION` event with before/after scores).

8. **Audit Trail & Reports**
   - Full chronological decision log, replay endpoint with sha256 fingerprint verification, JSON export and formatted TXT report downloads.

9. **Futuristic 3D Design**
   - Three.js & React Three Fiber hero neural network and 3D interactive agent arena.
   - Deep-space black and midnight navy glassmorphism with neon cyan & electric violet accents.

---

## Startup Guide

### Prerequisites
- Node.js (v18+)
- Python (3.10+)

### 1. Start the Backend API Server
```powershell
cd backend
# Create virtual environment if not already created:
python -m venv venv
.\venv\Scripts\pip install -r requirements.txt greenlet

# Start the FastAPI server (runs on http://localhost:8000)
.\venv\Scripts\uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Start the Frontend Application
```powershell
cd frontend
npm install
npm run dev
# The frontend will open at http://localhost:5173
```

---

## Environment & API Configuration
Copy `backend/.env.example` to `backend/.env` if needed (all values optional):
```ini
DATABASE_URL=sqlite:///./diverge.db
DIVERGE_API_KEY=            # optional LLM provider key (server-side only)
SANDBOX_TIMEOUT_SECONDS=3.0
```
*(By default, DIVERGE AI operates in zero-cost deterministic Demo Mode with pack-based proposals, AST challenges, and real sandbox test executions).*

The API key can also be set at runtime in **Settings → API Configuration**. It is stored in `backend/.secrets/llm_api_key` (git-ignored) and **never returned by any API endpoint** — responses only contain a mask such as `sk-1...abcd`. To return to Demo Mode, set `is_demo_mode: true`.

---

## Verification & Testing
Run the full backend test suite (55 tests: scoring invariants, analyzer/sandbox security, SPEC-ONLY fallback, concurrency E2E, blind-mode identity masking, API integration, live-progress wiring, and the original e2e verification tests):
```powershell
cd backend
$env:PYTHONPATH="."
.\venv\Scripts\python -m pytest tests\ -v
```
> Note: PowerShell may print `Exited with code 1` even on success because pytest writes its summary to stderr — read the final `… passed …` line.

Run only the original end-to-end verification tests:
```powershell
.\venv\Scripts\python -m pytest tests\test_e2e_verification.py -v
```

Manual live smoke test (boots the API in-process, submits a problem, polls to convergence, exercises override/replay/stats):
```powershell
.\venv\Scripts\python tests\live_test.py
```

Frontend production build (TypeScript + Vite):
```powershell
cd frontend
npm run build
```

---

## Documentation
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — system diagram, four phases, winner gates, security model, live-progress model.
- [`docs/API.md`](docs/API.md) — REST + WebSocket reference, verification semantics tables.
- [`backend/.env.example`](backend/.env.example) — environment template.
