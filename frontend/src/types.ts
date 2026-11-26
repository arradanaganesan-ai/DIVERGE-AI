export interface Agent {
  id: string;
  name: string;
  title: string;
  color: string;
  avatar_badge: string;
  bias: string;
  system_instruction: string;
}

export interface Proposal {
  id: string;
  agent_id: string;
  agent_name: string;
  agent_persona: string;
  title: string;
  approach: string;
  code_implementation?: string;
  assumptions: string[];
  risks: string[];
  expected_outcome?: string;
  subjective_confidence: number;
  functional_correctness: number;
  test_coverage: number;
  performance_score: number;
  reliability_score: number;
  security_risk_score: number;
  maintainability_score: number;
  final_evidence_score: number;
  test_pass_rate: number;
  execution_time_ms: number;
  is_winner: boolean;
  is_disqualified: boolean;
  autopsy_report?: string;
}

export interface Challenge {
  id: string;
  challenger_agent_id: string;
  target_proposal_id: string;
  category: string;
  severity: 'CRITICAL' | 'MAJOR' | 'MINOR';
  issue_description: string;
  supporting_argument: string;
  test_required?: string;
  response_from_owner?: string;
  status: 'UNRESOLVED' | 'RESOLVED' | 'DISPROVED';
  score_penalty: number;
}

export interface TestCase {
  id: string;
  name: string;
  category: string;
  input_data: string;
  expected_output: string;
  is_stress_test: boolean;
}

export interface TestExecution {
  id: string;
  proposal_id: string;
  test_case_id: string;
  status: 'PASSED' | 'FAILED' | 'ERROR' | 'NOT TESTED';
  actual_output?: string;
  execution_time_ms: number;
  memory_usage_kb: number;
  error_message?: string;
}

export interface DecisionEvent {
  id: string;
  phase: string;
  event_type: string;
  summary: string;
  evidence_payload: Record<string, any>;
  timestamp: string;
}

export interface AnalysisRun {
  id: string;
  problem_title: string;
  problem_description: string;
  domain: string;
  desired_outcome?: string;
  constraints: string[];
  language: string;
  expected_output?: string;
  evaluation_weights: Record<string, number>;
  status: 'PENDING' | 'DIVERGING' | 'CHALLENGING' | 'VERIFYING' | 'CONVERGED' | 'FAILED';
  winner_agent_id?: string;
  winner_status: string;
  winner_reason?: string;
  blind_mode: boolean;
  red_team_enabled: boolean;
  created_at: string;
  proposals: Proposal[];
  challenges: Challenge[];
  test_cases: TestCase[];
  decision_events: DecisionEvent[];
}

export interface SystemStats {
  total_runs: number;
  total_agents_activated: number;
  total_solutions_generated: number;
  total_tests_executed: number;
  verified_winners: number;
  average_evidence_score: number;
}
