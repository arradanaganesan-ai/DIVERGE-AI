"""
SPEC-ONLY fallback pack.

Used when no executable challenge pack matches the submitted problem AND no live
LLM provider is configured. In this mode the platform does NOT fabricate code or
test results: proposals are design documents, tests are rubric entries, and every
execution is honestly reported as NOT TESTED (which drives the scoring engine to
return NO VERIFIED WINNER rather than inventing a champion).
"""
from __future__ import annotations

from typing import List

from app.services.packs.base import ChallengePack, PackProposal, PackTest, register


@register
class GenericDesignPack(ChallengePack):
    key = "generic_design"
    name = "SPEC-ONLY Design Review"
    keywords = ()
    min_score = 999  # never wins the keyword contest; only used as fallback

    def proposals(self, problem_title, problem_description, constraints) -> List[PackProposal]:
        p = problem_title or "the submitted problem"
        return [
            PackProposal(
                agent_id="ARCHITECT",
                title=f"Layered Reference Architecture for: {p}",
                approach="Decomposes the problem into explicit layers (interface, domain logic, "
                         "storage, observability) with typed contracts between each boundary and "
                         "a clear failure-handling policy per layer.",
                code=None,
                assumptions=["The stated constraints fully describe the acceptance criteria",
                             "Deployment scale is unknown, so horizontal partitioning is assumed"],
                risks=["No executable contract was derivable from the submission, so nothing has "
                       "been empirically verified."],
                expected_outcome="A reviewable architecture document (not machine-verified).",
                confidence=0.88,
            ),
            PackProposal(
                agent_id="OPTIMIZER",
                title=f"Latency-Budget Design for: {p}",
                approach="Starts from a p99 latency budget and works backwards to data structures, "
                         "allocation strategy and lock granularity, with measured hot-path "
                         "assumptions called out explicitly.",
                code=None,
                assumptions=["Workload profile resembles the one implied by the description",
                             "Caches are permissible unless a constraint forbids them"],
                risks=["Performance claims are analytical only — no benchmark has been run."],
                expected_outcome="A performance argument (not machine-verified).",
                confidence=0.91,
            ),
            PackProposal(
                agent_id="CRITIC",
                title=f"Failure-Mode Analysis for: {p}",
                approach="Enumerates what can go wrong: malformed input, partial failure, clock "
                         "skew, unbounded growth and adversarial usage, then states the detection "
                         "signal for each.",
                code=None,
                assumptions=["Every unstated requirement is a potential defect",
                             "Absence of evidence is not evidence of correctness"],
                risks=["Critique itself cannot be executed; findings are hypotheses pending tests."],
                expected_outcome="A prioritised risk register (not machine-verified).",
                confidence=0.7,
            ),
            PackProposal(
                agent_id="INNOVATOR",
                title=f"Alternative Paradigm for: {p}",
                approach="Reframes the problem around an event-sourced / append-only model with "
                         "replayable state, trading simplicity for auditability and easy "
                         "counterfactual analysis.",
                code=None,
                assumptions=["Auditability outweighs operational simplicity here",
                             "Replay volume stays within storage budget"],
                risks=["Novel structure may be over-engineered for the actual scale."],
                expected_outcome="A design alternative (not machine-verified).",
                confidence=0.75,
            ),
            PackProposal(
                agent_id="VALIDATOR",
                title=f"Acceptance-Criteria Contract for: {p}",
                approach="Turns each stated constraint into a falsifiable acceptance criterion with "
                         "pre-conditions, post-conditions and the exact evidence that would refute "
                         "it.",
                code=None,
                assumptions=["The constraints list is complete and unambiguous",
                             "Each criterion can be checked by an independent reviewer"],
                risks=["Criteria without executable checks remain manual review steps."],
                expected_outcome="A verification plan (not machine-verified).",
                confidence=0.92,
            ),
        ]

    def tests(self, problem_title, problem_description, constraints) -> List[PackTest]:
        base = [
            PackTest(
                name="Rubric: stated constraints are all addressed",
                category="Functional",
                input_data="Manual review of each proposal against the constraint list",
                expected_output="All constraints addressed (human review)",
                runner_code="",
            ),
            PackTest(
                name="Rubric: edge and hostile inputs considered",
                category="Edge Case",
                input_data="Manual review of malformed / boundary input handling",
                expected_output="Boundary behaviour specified (human review)",
                runner_code="",
            ),
            PackTest(
                name="Rubric: concurrency and failure behaviour specified",
                category="Adversarial Stress",
                input_data="Manual review of concurrent and partial-failure behaviour",
                expected_output="Failure semantics specified (human review)",
                runner_code="",
            ),
        ]
        return base
