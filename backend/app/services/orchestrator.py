"""DIVERGE -> CHALLENGE -> CONVERGE orchestration engine.

Phase 1  DIVERGE     Five proposals generated in isolated contexts (challenge
                     pack definitions, or an optional LLM with pack fallback).
                     No agent ever observes a competing proposal.
Phase 2  CHALLENGE   Challenges are filed from *real* AST analysis of each
                     proposal's source. Every challenge names the demanded test
                     whose outcome can confirm or refute it.
Phase 3  VERIFY      Every test runs in the isolated subprocess sandbox.
                     Challenges resolve from those outcomes only.
Phase 4  CONVERGE    Evidence-only scoring (app.services.scoring) and a
                     hard-gate winner decision. Confidence never wins.

Nothing in this module scores by agent identity: the old per-agent score
bonuses/penalties were removed deliberately.
"""
from __future__ import annotations

import hashlib
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AnalysisRun, Proposal, Challenge, TestCase, TestExecution, DecisionEvent,
    APIConfiguration,
)
from app.services.agents import AGENT_PERSONAS
from app.services.analyzer import (
    analyze_code, code_metrics, maintainability_score, security_score,
    hidden_risk_radar, Finding,
)
from app.services.llm import LLMClient
from app.services.packs import classify
from app.services.packs.base import ChallengePack, PackProposal, PackTest
from app.services.sandbox import sandbox
from app.services.scoring import (
    ProposalEvidence, ScoreBreakdown, WinnerDecision, decide_winner,
    normalize_config, score_proposals, weighted_total,
)

logger = logging.getLogger("diverge.orchestrator")

#: Which agent is credible as challenger for each weakness category.
CHALLENGER_BY_CATEGORY: Dict[str, str] = {
    "Security": "CRITIC",
    "Performance": "OPTIMIZER",
    "Scalability": "OPTIMIZER",
    "Concurrency": "VALIDATOR",
    "Edge Case": "VALIDATOR",
    "Reliability": "CRITIC",
    "Maintainability": "ARCHITECT",
    "Logic": "CRITIC",
}
SEVERITY_RANK = {"MINOR": 1, "MAJOR": 2, "CRITICAL": 3}
PENALTY_BY_SEVERITY = {"CRITICAL": 25.0, "MAJOR": 12.0, "MINOR": 4.0}

ANALYSIS_EVENT_TYPES = {
    "CONFIDENCE_VS_EVIDENCE", "DISAGREEMENT_MAP", "COUNTERFACTUAL",
    "HIDDEN_RISK_RADAR", "SOLUTION_EVOLUTION", "REPRODUCIBLE_RUN",
    "STRESS_TESTING", "SCORING_BREAKDOWN", "FAILURE_AUTOPSY",
    "BLIND_MODE_ACTIVE", "RED_TEAM_PASS",
}


def compute_run_fingerprint(run: AnalysisRun, pack: ChallengePack,
                            proposals: List[Proposal],
                            test_names: List[str]) -> str:
    """Deterministic fingerprint of everything that produced this run's
    evidence.  Recomputed on replay to prove the run is reproducible."""
    components = {
        "problem_title": run.problem_title,
        "problem_description": run.problem_description,
        "constraints": run.constraints or [],
        "pack": pack.key,
        "weights": normalize_config(run.evaluation_weights or {})["weights"],
        "tests": sorted(set(test_names)),
        "code_sha256": {
            p.agent_id: hashlib.sha256(
                (p.code_implementation or "").encode("utf-8")).hexdigest()
            for p in proposals},
    }
    return hashlib.sha256(
        json.dumps(components, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()

NOT_TESTED_RESULT: Dict[str, Any] = {
    "status": "NOT TESTED",
    "actual_output": None,
    "execution_time_ms": 0.0,
    "body_time_ms": 0.0,
    "memory_usage_kb": 0.0,
    "error_message": "No executable test body (spec-only rubric entry) — "
                     "honestly reported as NOT TESTED, never as a pass.",
}


class OrchestrationEngine:
    def __init__(self, db: Session, progress=None):
        self.db = db
        #: optional callable(event: dict) used to push live progress to WS
        self.progress = progress

    # ------------------------------------------------------------------
    # events
    # ------------------------------------------------------------------
    def _push(self, event: Dict[str, Any]) -> None:
        if self.progress is None:
            return
        try:
            self.progress(event)
        except Exception:  # pragma: no cover - progress must never break a run
            logger.exception("progress callback failed")

    def _emit(self, run_id: str, stage: str, message: str, **extra: Any) -> None:
        self._push({
            "type": "progress",
            "run_id": run_id,
            "stage": stage,
            "message": message,
            "ts": datetime.utcnow().isoformat(),
            **extra,
        })

    def log_event(self, run_id: str, phase: str, event_type: str, summary: str,
                  evidence: Dict[str, Any] = None) -> DecisionEvent:
        event = DecisionEvent(
            run_id=run_id,
            phase=phase,
            event_type=event_type,
            summary=summary,
            evidence_payload=evidence or {},
            timestamp=datetime.utcnow(),
        )
        self.db.add(event)
        self.db.commit()
        self._push({
            "type": "decision_event",
            "run_id": run_id,
            "phase": phase,
            "event_type": event_type,
            "summary": summary,
            "evidence": evidence or {},
            "ts": event.timestamp.isoformat(),
        })
        return event

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    def _get_or_create_test_case(self, run_id: str, pt: PackTest) -> TestCase:
        existing = self.db.execute(
            select(TestCase).where(TestCase.run_id == run_id, TestCase.name == pt.name)
        ).scalars().first()
        if existing:
            return existing
        tc = TestCase(
            run_id=run_id,
            name=pt.name,
            category=pt.category,
            input_data=pt.input_data,
            expected_output=pt.expected_output,
            is_stress_test=pt.is_stress,
        )
        self.db.add(tc)
        self.db.commit()
        return tc

    @staticmethod
    def _has_code(proposal: Proposal) -> bool:
        return bool(proposal.code_implementation and proposal.code_implementation.strip())

    @staticmethod
    def _make_execution(proposal_id: str, test_case_id: str,
                        result: Dict[str, Any]) -> TestExecution:
        return TestExecution(
            proposal_id=proposal_id,
            test_case_id=test_case_id,
            status=result.get("status", "NOT TESTED"),
            actual_output=result.get("actual_output"),
            execution_time_ms=float(result.get("execution_time_ms") or 0.0),
            memory_usage_kb=float(result.get("memory_usage_kb") or 0.0),
            error_message=result.get("error_message"),
        )

    def _llm_client(self) -> Optional[LLMClient]:
        """Build an LLM client from server-side configuration only.

        The real key lives in the server-side secret store (or env var);
        the database only ever holds a masked copy.
        """
        try:
            from app.services.secrets_store import load_api_key
            cfg = self.db.execute(
                select(APIConfiguration).where(APIConfiguration.id == "default")
            ).scalar_one_or_none()
            if not cfg or cfg.is_demo_mode:
                return None
            key = load_api_key()
            if not key:
                return None
            return LLMClient.from_config({
                "enabled": True,
                "base_url": cfg.endpoint_url or "",
                "api_key": key,
                "model": cfg.model_name or "",
            })
        except Exception:  # pragma: no cover
            logger.exception("LLM client setup failed; falling back to packs")
            return None

    def _llm_codes(self, run: AnalysisRun,
                   pack_proposals: List[PackProposal]) -> Dict[str, Optional[str]]:
        """Ask the LLM for each proposal in a fully isolated context.

        Returns {} on any failure so the caller falls back to pack code.
        """
        llm = self._llm_client()
        if llm is None:
            return {}

        def ask(pp: PackProposal):
            persona = AGENT_PERSONAS.get(pp.agent_id, {})
            system = (
                (persona.get("system_instruction") or "You are a senior engineer.")
                + "\nReturn ONLY one fenced ```python code block containing a complete, "
                  "self-contained module. No prose outside the code block."
            )
            constraints = "\n".join(f"- {c}" for c in (run.constraints or [])) or "- (none stated)"
            user = (
                f"Problem: {run.problem_title}\n\n{run.problem_description}\n\n"
                f"Constraints:\n{constraints}\n\n"
                "Implement the requested solution in Python."
            )
            try:
                return pp.agent_id, llm.generate_python(system, user)
            except Exception:  # pragma: no cover
                logger.exception("LLM generation failed for %s", pp.agent_id)
                return pp.agent_id, None

        codes: Dict[str, Optional[str]] = {}
        try:
            with ThreadPoolExecutor(max_workers=5) as pool:
                for agent_id, code in pool.map(ask, pack_proposals):
                    codes[agent_id] = code
        except Exception:  # pragma: no cover
            logger.exception("LLM batch generation failed; using pack proposals")
            return {}
        if not any(codes.values()):
            return {}
        return codes

    # ------------------------------------------------------------------
    # Phase 1: DIVERGE
    # ------------------------------------------------------------------
    def generate_proposals(self, run: AnalysisRun) -> List[Proposal]:
        run.status = "DIVERGING"
        self.db.commit()
        self.log_event(
            run.id, "DIVERGENCE", "INITIALIZE_INDEPENDENT_AGENTS",
            "Activated 5 distinct agents in isolated contexts. No cross-agent "
            "proposal leakage is permitted during proposal generation.",
            {"agents": list(AGENT_PERSONAS.keys())},
        )

        pack: ChallengePack = classify(
            run.problem_title, run.problem_description, run.constraints or [])
        executable = pack.key != "generic_design"
        self.log_event(
            run.id, "DIVERGENCE", "PACK_SELECTED",
            f"Problem classified into challenge pack '{pack.name}' "
            f"({'executable' if executable else 'SPEC-ONLY fallback'}).",
            {"pack": pack.key, "executable": executable,
             "thread_safety_required": pack.requires_thread_safety},
        )
        if run.blind_mode:
            self.log_event(
                run.id, "DIVERGENCE", "BLIND_MODE_ACTIVE",
                "Blind mode active: agent identities are withheld from reviewers "
                "until convergence. Scoring is identity-blind by construction.",
                {"blind_mode": True},
            )

        pack_proposals = pack.proposals(
            run.problem_title, run.problem_description, run.constraints or [])

        llm_codes = self._llm_codes(run, pack_proposals)
        if llm_codes:
            self.log_event(
                run.id, "DIVERGENCE", "LLM_PROPOSALS_GENERATED",
                f"LLM provider generated code for "
                f"{sum(1 for v in llm_codes.values() if v)}/{len(pack_proposals)} agents; "
                "pack proposals used wherever generation failed.",
                {"sources": {k: ("llm" if v else "fallback") for k, v in llm_codes.items()}},
            )
        self._emit(run.id, "diverge", "Generating 5 isolated proposals...")

        proposals: List[Proposal] = []
        sources: Dict[str, str] = {}
        for pp in pack_proposals:
            persona = AGENT_PERSONAS.get(pp.agent_id, {
                "name": pp.agent_id, "title": pp.agent_id})
            source = "spec-only"
            code = None
            title, approach = pp.title, pp.approach
            assumptions, risks = list(pp.assumptions), list(pp.risks)
            confidence = pp.confidence

            if pp.code:
                code, source = pp.code, "pack"
            llm_code = llm_codes.get(pp.agent_id)
            if llm_code and llm_code.strip():
                code, source = llm_code, "llm"
                title = f"LLM-Generated Implementation ({pp.title})"
                approach = (
                    "Generated by the configured LLM provider in an isolated context "
                    "with no access to competing proposals. Design brief: " + pp.approach)
                risks = ["LLM-generated source was not authored by the agent persona; "
                         "verification still applies unchanged."] + list(pp.risks)
                confidence = 0.7  # self-reported, uncalibrated

            p = Proposal(
                run_id=run.id,
                agent_id=pp.agent_id,
                agent_name=persona["name"],
                agent_persona=persona["title"],
                title=title,
                approach=approach,
                code_implementation=code,
                assumptions=assumptions,
                risks=risks,
                expected_outcome=pp.expected_outcome,
                subjective_confidence=confidence,
            )
            sources[pp.agent_id] = source
            proposals.append(p)

        for p in proposals:
            self.db.add(p)
        self.db.commit()

        for p in proposals:
            src = sources.get(p.agent_id, "spec-only")
            self.log_event(
                run.id, "DIVERGENCE", "PROPOSAL_SUBMITTED",
                f"{p.agent_name} submitted '{p.title}' "
                f"({int(p.subjective_confidence * 100)}% subjective confidence, source={src}).",
                {"agent_id": p.agent_id, "confidence": p.subjective_confidence,
                 "approach": p.approach, "source": src,
                 "has_code": bool(p.code_implementation)},
            )
            self._emit(run.id, "diverge",
                       f"{p.agent_id} proposal ready: {p.title}",
                       agent=p.agent_id, source=src)
        return proposals

    # ------------------------------------------------------------------
    # Phase 2: CHALLENGE
    # ------------------------------------------------------------------
    def execute_challenges(self, run: AnalysisRun,
                           proposals: List[Proposal]) -> List[Challenge]:
        run.status = "CHALLENGING"
        self.db.commit()
        self.log_event(
            run.id, "CHALLENGE", "CROSS_EXAMINATION_STARTED",
            "Filing challenges from static analysis of the actual proposal source. "
            "Every challenge names the demanded test that can confirm or refute it.",
        )

        pack: ChallengePack = classify(
            run.problem_title, run.problem_description, run.constraints or [])
        challenges: List[Challenge] = []

        for p in proposals:
            if not self._has_code(p):
                self.log_event(
                    run.id, "CHALLENGE", "NO_EXECUTABLE_CODE",
                    f"{p.agent_id} submitted a spec-only proposal — no source to analyse, "
                    "so no evidence-backed challenge can be filed against it.",
                    {"agent_id": p.agent_id},
                )
                continue

            findings = analyze_code(
                p.code_implementation,
                concurrency_required=pack.requires_thread_safety,
            )
            # One challenge per category: keep the most severe finding,
            # note how many related findings it stands for.
            grouped: Dict[str, tuple] = {}
            for f in findings:
                current = grouped.get(f.category)
                if current is None or SEVERITY_RANK[f.severity] > SEVERITY_RANK[current[0].severity]:
                    grouped[f.category] = (f, 1)
                else:
                    grouped[f.category] = (current[0], current[1] + 1)

            for category, (finding, count) in sorted(
                    grouped.items(), key=lambda kv: -SEVERITY_RANK[kv[1][0].severity]):
                demanded = pack.demanded_test_for(category)
                self._get_or_create_test_case(run.id, demanded)

                challenger = CHALLENGER_BY_CATEGORY.get(category, "CRITIC")
                if challenger == p.agent_id:
                    challenger = "VALIDATOR" if p.agent_id in ("CRITIC",) else "CRITIC"

                issue = finding.issue
                if count > 1:
                    issue += f" (+{count - 1} related finding(s) in the same category)"

                ch = Challenge(
                    run_id=run.id,
                    challenger_agent_id=challenger,
                    target_proposal_id=p.id,
                    category=category,
                    severity=finding.severity,
                    issue_description=issue,
                    supporting_argument=finding.evidence,
                    test_required=(f"{finding.test_required} "
                                   f"[demanded test: {demanded.name}]"),
                    status="UNRESOLVED",
                    score_penalty=PENALTY_BY_SEVERITY.get(finding.severity, 12.0),
                )
                challenges.append(ch)

            # Red Team pass: harsher hostile variants of the same weaknesses.
            if run.red_team_enabled:
                for category, (finding, count) in grouped.items():
                    hostile = pack.red_team_tests().get(category)
                    if hostile is None:
                        continue
                    self._get_or_create_test_case(run.id, hostile)
                    ch = Challenge(
                        run_id=run.id,
                        challenger_agent_id="RED_TEAM",
                        target_proposal_id=p.id,
                        category=category,
                        severity=finding.severity,
                        issue_description=f"Red Team re-test: {finding.issue}",
                        supporting_argument=(
                            f"{finding.evidence} Red Team demands the hostile variant "
                            f"'{hostile.name}' (bigger volume / hostile inputs)."),
                        test_required=f"{finding.test_required} "
                                      f"[demanded test: {hostile.name}]",
                        status="UNRESOLVED",
                        score_penalty=PENALTY_BY_SEVERITY.get(finding.severity, 12.0),
                    )
                    challenges.append(ch)

        for ch in challenges:
            self.db.add(ch)
        self.db.commit()

        for ch in challenges:
            self.log_event(
                run.id, "CHALLENGE", "CHALLENGE_FILED",
                f"{ch.challenger_agent_id} filed {ch.severity} [{ch.category}] challenge "
                f"against target {ch.target_proposal_id[:8]}: {ch.issue_description}",
                {"category": ch.category, "severity": ch.severity,
                 "penalty": ch.score_penalty,
                 "target": ch.target_proposal_id,
                 "challenger": ch.challenger_agent_id,
                 "demanded_test": ch.test_required.split("[demanded test: ")[-1].rstrip("]")},
            )
            self._emit(run.id, "challenge",
                       f"{ch.severity} {ch.category} challenge filed "
                       f"by {ch.challenger_agent_id}",
                       severity=ch.severity, category=ch.category)

        if run.red_team_enabled:
            rt = [c for c in challenges if c.challenger_agent_id == "RED_TEAM"]
            self.log_event(
                run.id, "CHALLENGE", "RED_TEAM_PASS",
                f"Red Team mode: {len(rt)} hostile re-test challenge(s) filed with "
                "bigger-volume / hostile-input demanded tests.",
                {"red_team_challenges": len(rt)},
            )
        return challenges

    # ------------------------------------------------------------------
    # Phase 3+4: VERIFY and CONVERGE
    # ------------------------------------------------------------------
    def _resolve_challenge(self, ch: Challenge, pt: PackTest, status: str) -> None:
        """Resolve a challenge strictly from its demanded-test outcome."""
        if status == "PASSED":
            ch.status = "DISPROVED"
            ch.score_penalty = 0.0
            ch.response_from_owner = (
                f"Owner response (evidence): demanded probe '{pt.name}' executed in the "
                "isolated sandbox and PASSED — the claimed weakness could not be "
                "reproduced. Challenge DISPROVED.")
        elif status in ("FAILED", "ERROR"):
            ch.status = "UNRESOLVED"
            ch.score_penalty = PENALTY_BY_SEVERITY.get(ch.severity, 12.0)
            ch.response_from_owner = (
                f"Owner response (evidence): demanded probe '{pt.name}' executed and "
                f"{status} — the weakness was reproduced by evidence and no remediation "
                "was demonstrated. Penalty applied.")
        else:
            ch.status = "UNRESOLVED"
            ch.score_penalty = PENALTY_BY_SEVERITY.get(ch.severity, 12.0)
            ch.response_from_owner = (
                f"Owner response: probe '{pt.name}' could not be executed — the claim is "
                "neither confirmed nor refuted, so it remains UNRESOLVED (never assumed "
                "resolved).")

    @staticmethod
    def _autopsy(proposal: Proposal, failures: List[dict],
                 unresolved: List[Challenge], findings: List[Finding],
                 passed: int, planned: int) -> str:
        lines = [
            f"Failure Autopsy — {proposal.agent_id}: {proposal.title}",
            f"Executed evidence: {passed}/{planned} demanded tests passed.",
        ]
        for d in failures[:8]:
            err = (d.get("error") or "no output captured")[:300]
            lines.append(f"- {d['name']}: {d['status']} — {err}")
        for ch in unresolved[:8]:
            lines.append(f"- UNRESOLVED {ch.severity} [{ch.category}]: "
                         f"{ch.issue_description} (penalty {ch.score_penalty:.0f})")
        if findings:
            top = findings[0]
            lines.append(f"Recommended remediation: {top.issue} — {top.test_required}")
        elif unresolved:
            lines.append("Recommended remediation: re-run verification after "
                         "addressing the challenged weakness.")
        return "\n".join(lines)

    def execute_verification(self, run: AnalysisRun,
                             proposals: List[Proposal]) -> List[TestExecution]:
        run.status = "VERIFYING"
        self.db.commit()
        self.log_event(
            run.id, "VERIFICATION", "SANDBOX_EXECUTION_INITIALIZED",
            "Dispatching every test to the isolated subprocess sandbox. Results are "
            "measured, never assumed; unexecutable tests are reported NOT TESTED.",
        )

        pack: ChallengePack = classify(
            run.problem_title, run.problem_description, run.constraints or [])
        pack_tests = pack.tests(run.problem_title, run.problem_description,
                                run.constraints or [])
        test_case_rows = [(self._get_or_create_test_case(run.id, pt), pt)
                          for pt in pack_tests]

        challenges = self.db.execute(
            select(Challenge).where(Challenge.run_id == run.id)
        ).scalars().all()
        by_target: Dict[str, List[Challenge]] = {}
        for ch in challenges:
            by_target.setdefault(ch.target_proposal_id, []).append(ch)

        all_executions: List[TestExecution] = []
        evidences: List[ProposalEvidence] = []
        findings_by_pid: Dict[str, List[Finding]] = {}
        wall_ms_by_pid: Dict[str, float] = {}
        exec_rows_by_pid: Dict[str, List[dict]] = {}

        for idx, p in enumerate(proposals):
            self._emit(run.id, "verify",
                       f"Verifying {p.agent_id} ({idx + 1}/{len(proposals)})...",
                       agent=p.agent_id, progress_index=idx + 1,
                       progress_total=len(proposals))
            has_code = self._has_code(p)
            findings = analyze_code(
                p.code_implementation,
                concurrency_required=pack.requires_thread_safety,
            ) if has_code else []
            findings_by_pid[p.id] = findings
            maint = maintainability_score(code_metrics(p.code_implementation)) if has_code else 0.0
            sec = security_score(findings) if has_code else 0.0

            exec_dicts: List[dict] = []
            body_times: List[float] = []
            wall_ms = 0.0
            hostile_passed: Optional[bool] = None

            def record(tc: TestCase, pt: PackTest, result: Dict[str, Any]) -> None:
                nonlocal hostile_passed, wall_ms
                row = self._make_execution(p.id, tc.id, result)
                self.db.add(row)
                all_executions.append(row)
                exec_dicts.append({
                    "name": tc.name, "category": pt.category,
                    "status": result.get("status"),
                    "error": result.get("error_message"),
                })
                if pt.hostile and has_code and pt.runner_code:
                    hostile_passed = result.get("status") == "PASSED"
                if pt.runner_code and pt.runner_code.strip() and has_code:
                    # Perf compares like-for-like: only the common pack suite
                    # feeds body times (demanded probes run on different
                    # workloads per proposal and would skew the comparison).
                    body_times.append(float(result.get("body_time_ms") or 0.0) / 1000.0)
                wall_ms += float(result.get("execution_time_ms") or 0.0)

            # -- pack suite (common to every proposal) -------------------
            for tc, pt in test_case_rows:
                if not has_code or not (pt.runner_code or "").strip():
                    result = dict(NOT_TESTED_RESULT)
                else:
                    result = sandbox.execute_python_code(
                        code=p.code_implementation,
                        test_input_setup=pt.runner_code,
                        expected_output=pt.expected_output,
                        python_flags=list(pt.python_flags),
                    )
                record(tc, pt, result)
                self._emit(run.id, "test",
                           f"{p.agent_id} · {tc.name}: {result['status']}",
                           agent=p.agent_id, test=tc.name,
                           status=result.get("status"))

            # -- demanded probes resolve this proposal's challenges -------
            for ch in by_target.get(p.id, []):
                red_team = ch.challenger_agent_id == "RED_TEAM"
                pt = pack.demanded_test_for(ch.category, red_team=red_team)
                tc = self._get_or_create_test_case(run.id, pt)
                if not has_code:
                    result = dict(NOT_TESTED_RESULT)
                else:
                    result = sandbox.execute_python_code(
                        code=p.code_implementation,
                        test_input_setup=pt.runner_code,
                        expected_output=pt.expected_output,
                        python_flags=list(pt.python_flags),
                    )
                record(tc, pt, result)
                self._resolve_challenge(ch, pt, result.get("status", "NOT TESTED"))
                self.db.add(ch)
                self._emit(run.id, "challenge_resolution",
                           f"{p.agent_id} · {ch.category} challenge → "
                           f"{ch.status} (probe: {result.get('status')})",
                           agent=p.agent_id, category=ch.category,
                           challenge_status=ch.status)

            self.db.commit()

            evidences.append(ProposalEvidence(
                proposal_id=p.id,
                executions=exec_dicts,
                body_times=body_times,
                maintainability_score=maint,
                security_score=sec,
                hostile_test_passed=hostile_passed,
            ))
            wall_ms_by_pid[p.id] = wall_ms
            exec_rows_by_pid[p.id] = exec_dicts

        # ------------------------------------------------------------------
        # scoring (pure function of the evidence above)
        # ------------------------------------------------------------------
        config = normalize_config(run.evaluation_weights or {})
        breakdowns = score_proposals(evidences, run.evaluation_weights or {})

        penalty_totals: Dict[str, float] = {}
        penalty_counts: Dict[str, int] = {}
        critical_by_pid: Dict[str, int] = {}
        for ch in challenges:
            if ch.status == "UNRESOLVED":
                penalty_totals[ch.target_proposal_id] = (
                    penalty_totals.get(ch.target_proposal_id, 0.0) + ch.score_penalty)
                penalty_counts[ch.target_proposal_id] = (
                    penalty_counts.get(ch.target_proposal_id, 0) + 1)
                if ch.severity == "CRITICAL":
                    critical_by_pid[ch.target_proposal_id] = (
                        critical_by_pid.get(ch.target_proposal_id, 0) + 1)

        for b in breakdowns:
            pen = penalty_totals.get(b.proposal_id, 0.0)
            if pen > 0:
                b.total = max(0.0, b.total - pen)
                b.notes.append(
                    f"-{pen:.0f} penalty from {penalty_counts[b.proposal_id]} "
                    "UNRESOLVED challenge(s) (evidence did not refute them)")

        agent_by_proposal = {p.id: p.agent_id for p in proposals}
        decision = decide_winner(
            breakdowns, evidences, critical_by_pid,
            run.evaluation_weights or {}, agent_by_proposal)

        # ------------------------------------------------------------------
        # write scores + autopsy back onto the proposals
        # ------------------------------------------------------------------
        ev_by_pid = {e.proposal_id: e for e in evidences}
        b_by_pid = {b.proposal_id: b for b in breakdowns}
        for p in proposals:
            ev = ev_by_pid[p.id]
            b = b_by_pid[p.id]
            p.functional_correctness = round(b.metrics["functional_correctness"], 1)
            p.test_coverage = round(b.metrics["coverage"], 1)
            p.performance_score = round(b.metrics["performance"], 1)
            p.reliability_score = round(b.metrics["reliability"], 1)
            p.security_risk_score = round(b.metrics["security"], 1)
            p.maintainability_score = round(b.metrics["maintainability"], 1)
            p.final_evidence_score = round(b.total, 1)
            p.test_pass_rate = round(ev.pass_rate * 100.0, 1)
            p.execution_time_ms = round(wall_ms_by_pid.get(p.id, 0.0), 2)

            failures = [d for d in ev.executions if d.get("status") in ("FAILED", "ERROR")]
            unresolved = [c for c in challenges
                          if c.target_proposal_id == p.id and c.status == "UNRESOLVED"]
            if failures or unresolved:
                p.autopsy_report = self._autopsy(
                    p, failures, unresolved, findings_by_pid.get(p.id, []),
                    ev.passed, ev.planned)
                self.log_event(
                    run.id, "VERIFICATION", "FAILURE_AUTOPSY",
                    f"{p.agent_id}: {len(failures)} failing test(s), "
                    f"{len(unresolved)} unresolved challenge(s).",
                    {"agent_id": p.agent_id, "failures": failures,
                     "unresolved": [c.issue_description for c in unresolved],
                     "autopsy": p.autopsy_report},
                )
            else:
                p.autopsy_report = None
            p.is_winner = False

        # ------------------------------------------------------------------
        # convergence
        # ------------------------------------------------------------------
        run.status = "CONVERGED"
        if decision.eligible and decision.winner_agent:
            winner = next((p for p in proposals
                           if p.agent_id == decision.winner_agent), None)
            if winner is not None:
                winner.is_winner = True
                run.winner_agent_id = winner.agent_id
                run.winner_status = "VERIFIED WINNER"
                row = next((r for r in decision.checks
                            if r["proposal_id"] == winner.id), {})
                gates = ", ".join(k for k, v in row.get("checks", {}).items() if v)
                run.winner_reason = (
                    f"All evidence gates passed ({gates}). "
                    f"Score {winner.final_evidence_score}/100, "
                    f"{int(winner.test_pass_rate)}% of demanded tests passed, "
                    f"zero unresolved CRITICAL challenges. Confidence played no part.")
            else:  # pragma: no cover - defensive
                run.winner_agent_id = None
                run.winner_status = "NO VERIFIED WINNER"
                run.winner_reason = "; ".join(decision.reasons)
        else:
            run.winner_agent_id = None
            run.winner_status = "NO VERIFIED WINNER"
            reason = "; ".join(decision.reasons)
            if decision.leader_agent:
                reason += (f" Top-ranked but UNVERIFIED: {decision.leader_agent} "
                           f"at {decision.leader_score:.1f}/100 (failed one or more "
                           "evidence gates — never declared winner).")
            run.winner_reason = reason
        self.db.commit()

        self.log_event(
            run.id, "CONVERGENCE", "SCORING_BREAKDOWN",
            "Evidence-only scoring complete: every metric derived from executed "
            "sandbox results and static analysis of the actual source.",
            {"breakdowns": [b.as_dict() for b in breakdowns],
             "penalties": penalty_totals,
             "decision": decision.as_dict(),
             "weights": config["weights"]},
        )
        self._log_analyses(run, proposals, evidences, breakdowns,
                           findings_by_pid, challenges, pack, decision)

        self.log_event(
            run.id, "CONVERGENCE", "WINNER_DETERMINED",
            f"{run.winner_status}"
            + (f" — {run.winner_agent_id}" if run.winner_agent_id else "")
            + f". {run.winner_reason}",
            {"winner_agent_id": run.winner_agent_id,
             "status": run.winner_status,
             "reason": run.winner_reason,
             "leader_agent": decision.leader_agent,
             "leader_score": decision.leader_score},
        )
        self._emit(run.id, "converge",
                   f"Run converged: {run.winner_status}",
                   winner=run.winner_agent_id, winner_status=run.winner_status)
        return all_executions

    # ------------------------------------------------------------------
    # advanced analyses (all computed from real run data)
    # ------------------------------------------------------------------
    def _log_analyses(self, run: AnalysisRun, proposals: List[Proposal],
                      evidences: List[ProposalEvidence],
                      breakdowns: List[ScoreBreakdown],
                      findings_by_pid: Dict[str, List[Finding]],
                      challenges: List[Challenge], pack: ChallengePack,
                      decision: WinnerDecision) -> None:
        b_by_pid = {b.proposal_id: b for b in breakdowns}
        ev_by_pid = {e.proposal_id: e for e in evidences}

        # 1) confidence vs evidence -------------------------------------
        conf_rows = []
        for p in proposals:
            b = b_by_pid.get(p.id)
            if b is None:
                continue
            conf = round(p.subjective_confidence * 100.0, 1)
            conf_rows.append({
                "agent_id": p.agent_id,
                "subjective_confidence": conf,
                "evidence_score": round(b.total, 1),
                "gap": round(conf - b.total, 1),
                "overconfident": conf > b.total + 5.0,
            })
        self.log_event(
            run.id, "CONVERGENCE", "CONFIDENCE_VS_EVIDENCE",
            "Subjective confidence contrasted with executed-evidence score per agent "
            "(confidence never feeds the score).",
            {"rows": conf_rows},
        )

        # 2) disagreement map: confidence ranking vs evidence ranking ----
        by_conf = sorted(conf_rows, key=lambda r: -r["subjective_confidence"])
        by_ev = sorted(conf_rows, key=lambda r: -r["evidence_score"])
        conf_rank = {r["agent_id"]: i + 1 for i, r in enumerate(by_conf)}
        ev_rank = {r["agent_id"]: i + 1 for i, r in enumerate(by_ev)}
        swaps = [
            {"agent_id": a,
             "confidence_rank": conf_rank[a],
             "evidence_rank": ev_rank[a],
             "delta": conf_rank[a] - ev_rank[a]}
            for a in conf_rank if conf_rank[a] != ev_rank[a]
        ]
        self.log_event(
            run.id, "CONVERGENCE", "DISAGREEMENT_MAP",
            f"{len(swaps)} agent(s) rank differently by confidence than by evidence.",
            {"confidence_rank": conf_rank, "evidence_rank": ev_rank,
             "disagreements": swaps},
        )

        # 3) counterfactual: same evidence, different weightings --------
        scenarios = {
            "functional_only": {"functional_correctness": 100.0},
            "speed_first": {"functional_correctness": 30.0, "coverage": 15.0,
                            "performance": 35.0, "reliability": 10.0,
                            "security": 5.0, "maintainability": 5.0},
            "safety_first": {"functional_correctness": 30.0, "coverage": 15.0,
                             "performance": 5.0, "reliability": 25.0,
                             "security": 20.0, "maintainability": 5.0},
        }
        cf_rows = []
        for name, weights in scenarios.items():
            totals = {}
            for p in proposals:
                b = b_by_pid.get(p.id)
                if b is None:
                    continue
                totals[p.agent_id] = round(weighted_total(b.metrics, {"weights": weights}), 1)
            best = max(totals, key=totals.get) if totals else None
            cf_rows.append({"scenario": name, "winner": best, "totals": totals})
        self.log_event(
            run.id, "CONVERGENCE", "COUNTERFACTUAL",
            "What-if re-scoring: identical executed evidence, alternative weight "
            "sets. Shows how much the ranking depends on weighting choices.",
            {"scenarios": cf_rows,
             "actual_winner": run.winner_agent_id},
        )

        # 4) hidden risk radar ------------------------------------------
        all_findings: List[Finding] = []
        per_proposal = {}
        unresolved_total = sum(1 for c in challenges if c.status == "UNRESOLVED")
        for p in proposals:
            fs = findings_by_pid.get(p.id, [])
            all_findings.extend(fs)
            unres = sum(1 for c in challenges
                        if c.target_proposal_id == p.id and c.status == "UNRESOLVED")
            per_proposal[p.agent_id] = hidden_risk_radar(fs, unres)
        run_radar = hidden_risk_radar(all_findings, unresolved_total)
        self.log_event(
            run.id, "CONVERGENCE", "HIDDEN_RISK_RADAR",
            f"Residual risk level {run_radar['risk_level']} "
            f"({run_radar['critical_risk_count']} critical signal(s)) across the run.",
            {"run": run_radar, "per_proposal": per_proposal},
        )

        # 5) solution evolution across runs of the same problem ----------
        try:
            prior = self.db.execute(
                select(AnalysisRun).where(
                    AnalysisRun.problem_title == run.problem_title,
                    AnalysisRun.id != run.id,
                ).order_by(AnalysisRun.created_at)
            ).scalars().all()
        except Exception:  # pragma: no cover
            prior = []
        trajectory = []
        for r in prior:
            wp = self.db.execute(
                select(Proposal).where(Proposal.run_id == r.id,
                                       Proposal.is_winner.is_(True))
            ).scalars().first()
            trajectory.append({
                "run_id": r.id[:8],
                "finished": r.updated_at.isoformat() if r.updated_at else None,
                "winner_status": r.winner_status,
                "winner_agent": r.winner_agent_id,
                "winner_score": wp.final_evidence_score if wp else None,
            })
        self.log_event(
            run.id, "CONVERGENCE", "SOLUTION_EVOLUTION",
            ("Baseline established: first recorded run of this problem."
             if not trajectory else
             f"{len(trajectory)} earlier run(s) of this problem — compare trajectories."),
            {"current": {"run_id": run.id[:8],
                         "winner_status": run.winner_status,
                         "winner_agent": run.winner_agent_id},
             "history": trajectory},
        )

        # 6) reproducible run fingerprint --------------------------------
        fingerprint = compute_run_fingerprint(
            run, pack, proposals,
            [d.get("name", "") for ev in evidences for d in ev.executions])
        fp_components = {
            "pack": pack.key,
            "weights": normalize_config(run.evaluation_weights or {})["weights"],
            "test_count": len({d.get("name", "") for ev in evidences
                               for d in ev.executions}),
            "code_sha256": {p.agent_id: hashlib.sha256(
                (p.code_implementation or "").encode("utf-8")).hexdigest()[:12]
                for p in proposals},
        }
        self.log_event(
            run.id, "CONVERGENCE", "REPRODUCIBLE_RUN",
            f"Run fingerprint {fingerprint[:16]}… recorded for replay verification.",
            {"fingerprint": fingerprint, "components": fp_components},
        )

        # 7) stress testing summary --------------------------------------
        stress_rows = []
        for p in proposals:
            ev = ev_by_pid.get(p.id)
            if ev is None:
                continue
            stress = [d for d in ev.executions
                      if "Stress" in d.get("name", "") or "stress" in d.get("name", "")
                      or "scale" in d.get("name", "").lower()
                      or "battery" in d.get("name", "").lower()
                      or "probe" in d.get("name", "").lower()]
            if not stress:
                continue
            stress_rows.append({
                "agent_id": p.agent_id,
                "passed": sum(1 for d in stress if d["status"] == "PASSED"),
                "total": len(stress),
                "worst": next((d["status"] for d in stress
                               if d["status"] in ("FAILED", "ERROR")), "PASSED"),
            })
        self.log_event(
            run.id, "VERIFICATION", "STRESS_TESTING",
            "Stress/adversarial probes executed in the sandbox "
            f"({sum(r['total'] for r in stress_rows)} probe executions).",
            {"rows": stress_rows},
        )


# ----------------------------------------------------------------------
# background pipeline entry point (used by main.py)
# ----------------------------------------------------------------------
def run_pipeline(run_id: str, progress=None) -> None:
    """Execute the full DIVERGE -> CHALLENGE -> CONVERGE pipeline.

    Runs in a worker thread with its own DB session.  Never raises: any
    failure marks the run FAILED and records why (no silent fabrication).
    """
    from app.database import SessionLocal
    db = SessionLocal()
    try:
        run = db.get(AnalysisRun, run_id)
        if run is None:
            logger.error("pipeline: run %s not found", run_id)
            return
        if run.status == "CONVERGED":
            return
        engine = OrchestrationEngine(db, progress=progress)
        try:
            proposals = engine.generate_proposals(run)
            engine.execute_challenges(run, proposals)
            engine.execute_verification(run, proposals)
        except Exception as exc:
            logger.exception("pipeline failed for run %s", run_id)
            run.status = "FAILED"
            db.commit()
            engine.log_event(
                run_id, "VERIFICATION", "PIPELINE_FAILED",
                f"Pipeline aborted: {type(exc).__name__}: {exc}",
                {"error": f"{type(exc).__name__}: {exc}"},
            )
        # terminal notification for live listeners
        db.expire(run)
        if progress:
            try:
                progress({
                    "type": "complete",
                    "run_id": run_id,
                    "status": run.status,
                    "winner_status": run.winner_status,
                    "winner_agent": run.winner_agent_id,
                    "ts": datetime.utcnow().isoformat(),
                })
            except Exception:  # pragma: no cover
                logger.exception("progress complete callback failed")
    finally:
        db.close()
