from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

class ProblemSubmissionRequest(BaseModel):
    problem_title: str = Field(..., description="Problem title")
    problem_description: str = Field(..., description="Detailed description")
    domain: str = Field(default="Software Engineering")
    desired_outcome: Optional[str] = None
    constraints: List[str] = Field(default_factory=list)
    language: str = Field(default="python")
    expected_output: Optional[str] = None
    evaluation_weights: Optional[Dict[str, float]] = None
    blind_mode: bool = False
    red_team_enabled: bool = False

class HumanOverrideRequest(BaseModel):
    rejected_winner_id: Optional[str] = None
    new_winner_id: Optional[str] = None
    override_reason: str
    custom_weights: Optional[Dict[str, float]] = None

class APIConfigUpdate(BaseModel):
    provider_name: str
    model_name: str
    api_key: Optional[str] = None
    endpoint_url: Optional[str] = None
    is_demo_mode: bool = True

class ProposalResponse(BaseModel):
    id: str
    agent_id: str
    agent_name: str
    agent_persona: str
    title: str
    approach: str
    code_implementation: Optional[str]
    assumptions: List[str]
    risks: List[str]
    expected_outcome: Optional[str]
    subjective_confidence: float
    functional_correctness: float
    test_coverage: float
    performance_score: float
    reliability_score: float
    security_risk_score: float
    maintainability_score: float
    final_evidence_score: float
    test_pass_rate: float
    execution_time_ms: float
    is_winner: bool
    is_disqualified: bool
    autopsy_report: Optional[str]

    class Config:
        from_attributes = True

class ChallengeResponse(BaseModel):
    id: str
    challenger_agent_id: str
    target_proposal_id: str
    category: str
    severity: str
    issue_description: str
    supporting_argument: str
    test_required: Optional[str]
    response_from_owner: Optional[str]
    status: str
    score_penalty: float

    class Config:
        from_attributes = True

class TestCaseResponse(BaseModel):
    id: str
    name: str
    category: str
    input_data: str
    expected_output: str
    is_stress_test: bool

    class Config:
        from_attributes = True

class TestExecutionResponse(BaseModel):
    id: str
    proposal_id: str
    test_case_id: str
    status: str
    actual_output: Optional[str]
    execution_time_ms: float
    memory_usage_kb: float
    error_message: Optional[str]

    class Config:
        from_attributes = True

class DecisionEventResponse(BaseModel):
    id: str
    phase: str
    event_type: str
    summary: str
    evidence_payload: Dict[str, Any]
    timestamp: datetime

    class Config:
        from_attributes = True

class AnalysisRunDetail(BaseModel):
    id: str
    problem_title: str
    problem_description: str
    domain: str
    desired_outcome: Optional[str]
    constraints: List[str]
    language: str
    expected_output: Optional[str]
    evaluation_weights: Dict[str, float]
    status: str
    winner_agent_id: Optional[str]
    winner_status: str
    winner_reason: Optional[str]
    blind_mode: bool
    red_team_enabled: bool
    #: True when identities were masked for this response (blind run,
    #: not yet converged). False for every non-blind or terminal run.
    blind_masked: bool = False
    created_at: datetime
    proposals: List[ProposalResponse] = []
    challenges: List[ChallengeResponse] = []
    test_cases: List[TestCaseResponse] = []
    decision_events: List[DecisionEventResponse] = []

    class Config:
        from_attributes = True
