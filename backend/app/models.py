import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from sqlalchemy import String, Text, Float, Integer, Boolean, DateTime, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base

def generate_uuid() -> str:
    return str(uuid.uuid4())

class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    runs: Mapped[List["AnalysisRun"]] = relationship("AnalysisRun", back_populates="project", cascade="all, delete-orphan")


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    project_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("projects.id"), nullable=True)
    problem_title: Mapped[str] = mapped_column(String(255), nullable=False)
    problem_description: Mapped[str] = mapped_column(Text, nullable=False)
    domain: Mapped[str] = mapped_column(String(100), default="Software Engineering")
    desired_outcome: Mapped[str] = mapped_column(Text, nullable=True)
    constraints: Mapped[List[str]] = mapped_column(JSON, default=list)
    language: Mapped[str] = mapped_column(String(50), default="python")
    expected_output: Mapped[str] = mapped_column(Text, nullable=True)
    evaluation_weights: Mapped[Dict[str, float]] = mapped_column(JSON, default=dict)
    
    status: Mapped[str] = mapped_column(String(50), default="PENDING") # PENDING, DIVERGING, CHALLENGING, VERIFYING, CONVERGED, FAILED
    winner_agent_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    winner_status: Mapped[str] = mapped_column(String(50), default="UNVERIFIED") # VERIFIED WINNER, PROVISIONAL WINNER, NO VERIFIED WINNER
    winner_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    blind_mode: Mapped[bool] = mapped_column(Boolean, default=False)
    red_team_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    project: Mapped[Optional[Project]] = relationship("Project", back_populates="runs")
    proposals: Mapped[List["Proposal"]] = relationship("Proposal", back_populates="run", cascade="all, delete-orphan")
    challenges: Mapped[List["Challenge"]] = relationship("Challenge", back_populates="run", cascade="all, delete-orphan")
    test_cases: Mapped[List["TestCase"]] = relationship("TestCase", back_populates="run", cascade="all, delete-orphan")
    decision_events: Mapped[List["DecisionEvent"]] = relationship("DecisionEvent", back_populates="run", cascade="all, delete-orphan")


class Proposal(Base):
    __tablename__ = "proposals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("analysis_runs.id"), nullable=False)
    agent_id: Mapped[str] = mapped_column(String(50), nullable=False) # ARCHITECT, OPTIMIZER, CRITIC, INNOVATOR, VALIDATOR
    agent_name: Mapped[str] = mapped_column(String(100), nullable=False)
    agent_persona: Mapped[str] = mapped_column(String(100), nullable=False)
    
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    approach: Mapped[str] = mapped_column(Text, nullable=False)
    code_implementation: Mapped[str] = mapped_column(Text, nullable=True)
    assumptions: Mapped[List[str]] = mapped_column(JSON, default=list)
    risks: Mapped[List[str]] = mapped_column(JSON, default=list)
    expected_outcome: Mapped[str] = mapped_column(Text, nullable=True)
    subjective_confidence: Mapped[float] = mapped_column(Float, default=0.85)
    
    # Evidence-based Scoring Breakdown
    functional_correctness: Mapped[float] = mapped_column(Float, default=0.0)
    test_coverage: Mapped[float] = mapped_column(Float, default=0.0)
    performance_score: Mapped[float] = mapped_column(Float, default=0.0)
    reliability_score: Mapped[float] = mapped_column(Float, default=0.0)
    security_risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    maintainability_score: Mapped[float] = mapped_column(Float, default=0.0)
    final_evidence_score: Mapped[float] = mapped_column(Float, default=0.0)
    
    test_pass_rate: Mapped[float] = mapped_column(Float, default=0.0)
    execution_time_ms: Mapped[float] = mapped_column(Float, default=0.0)
    is_winner: Mapped[bool] = mapped_column(Boolean, default=False)
    is_disqualified: Mapped[bool] = mapped_column(Boolean, default=False)
    disqualification_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    autopsy_report: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    run: Mapped[AnalysisRun] = relationship("AnalysisRun", back_populates="proposals")
    test_executions: Mapped[List["TestExecution"]] = relationship("TestExecution", back_populates="proposal", cascade="all, delete-orphan")


class Challenge(Base):
    __tablename__ = "challenges"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("analysis_runs.id"), nullable=False)
    challenger_agent_id: Mapped[str] = mapped_column(String(50), nullable=False)
    target_proposal_id: Mapped[str] = mapped_column(String(36), ForeignKey("proposals.id"), nullable=False)
    
    category: Mapped[str] = mapped_column(String(100), nullable=False) # Security, Performance, Edge Case, Logic, Scalability
    severity: Mapped[str] = mapped_column(String(50), nullable=False) # CRITICAL, MAJOR, MINOR
    issue_description: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_argument: Mapped[Text] = mapped_column(Text, nullable=False)
    test_required: Mapped[str] = mapped_column(Text, nullable=True)
    
    response_from_owner: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="UNRESOLVED") # UNRESOLVED, RESOLVED, DISPROVED
    score_penalty: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    run: Mapped[AnalysisRun] = relationship("AnalysisRun", back_populates="challenges")


class TestCase(Base):
    __tablename__ = "test_cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("analysis_runs.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(100), default="Functional") # Functional, Edge Case, Adversarial Stress, Performance
    input_data: Mapped[str] = mapped_column(Text, nullable=False)
    expected_output: Mapped[str] = mapped_column(Text, nullable=False)
    is_stress_test: Mapped[bool] = mapped_column(Boolean, default=False)

    run: Mapped[AnalysisRun] = relationship("AnalysisRun", back_populates="test_cases")
    executions: Mapped[List["TestExecution"]] = relationship("TestExecution", back_populates="test_case", cascade="all, delete-orphan")


class TestExecution(Base):
    __tablename__ = "test_executions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    proposal_id: Mapped[str] = mapped_column(String(36), ForeignKey("proposals.id"), nullable=False)
    test_case_id: Mapped[str] = mapped_column(String(36), ForeignKey("test_cases.id"), nullable=False)
    
    status: Mapped[str] = mapped_column(String(50), default="NOT TESTED") # PASSED, FAILED, ERROR, NOT TESTED
    actual_output: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    execution_time_ms: Mapped[float] = mapped_column(Float, default=0.0)
    memory_usage_kb: Mapped[float] = mapped_column(Float, default=0.0)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    executed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    proposal: Mapped[Proposal] = relationship("Proposal", back_populates="test_executions")
    test_case: Mapped[TestCase] = relationship("TestCase", back_populates="executions")


class DecisionEvent(Base):
    __tablename__ = "decision_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("analysis_runs.id"), nullable=False)
    phase: Mapped[str] = mapped_column(String(50), nullable=False) # PROBLEM_SUBMISSION, DIVERGENCE, CHALLENGE, VERIFICATION, CONVERGENCE, OVERRIDE
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_payload: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    run: Mapped[AnalysisRun] = relationship("AnalysisRun", back_populates="decision_events")


class APIConfiguration(Base):
    __tablename__ = "api_configurations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default="default")
    provider_name: Mapped[str] = mapped_column(String(100), default="Demo Mode") # OpenAI, Anthropic, Gemini, Groq, Ollama, Demo Mode
    model_name: Mapped[str] = mapped_column(String(100), default="diverge-deterministic-v1")
    api_key_masked: Mapped[str] = mapped_column(String(100), default="")
    endpoint_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_demo_mode: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
