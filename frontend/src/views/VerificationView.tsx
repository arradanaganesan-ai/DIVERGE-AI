import React, { useEffect, useState } from 'react';
import { AnalysisRun, TestExecution, TestCase } from '../types';
import { api } from '../services/api';
import { FlaskConical, Terminal, CheckCircle2, XCircle, AlertCircle, Clock, ShieldCheck } from 'lucide-react';
import { AGENT_CONFIGS } from '../constants';

interface VerificationViewProps {
  run: AnalysisRun;
}

export const VerificationView: React.FC<VerificationViewProps> = ({ run }) => {
  const [executions, setExecutions] = useState<TestExecution[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadExecutions() {
      try {
        const data = await api.getExecutions(run.id);
        setExecutions(data);
      } catch (err) {
        console.error('Failed to load test executions', err);
      } finally {
        setLoading(false);
      }
    }
    loadExecutions();
  }, [run.id]);

  const testCases = run.test_cases || [];
  const proposals = run.proposals || [];

  return (
    <div className="max-w-7xl mx-auto px-4 py-8 space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2 text-xs font-mono text-emerald-400">
            <FlaskConical className="w-4 h-4" />
            <span>PHASE 3: SUBPROCESS SANDBOX & EVIDENCE TESTING LAB</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-white mt-1">Verification Lab</h1>
          <p className="text-xs text-gray-400 mt-1">
            Real code execution outcomes. Never fabricated. Unexecuted assertions are marked NOT TESTED.
          </p>
        </div>

        <div className="flex items-center space-x-2 text-xs font-mono bg-space-850 px-3 py-1.5 rounded-lg border border-white/10">
          <span className="text-gray-400">SANDBOX GUARANTEE:</span>
          <span className="text-cyber-cyan font-bold">ISOLATED OS PROCESS (3.0s TIMEOUT)</span>
        </div>
      </div>

      {/* Test Cases Inventory */}
      <div className="glass-panel p-5 rounded-xl space-y-3">
        <h3 className="text-xs font-mono text-gray-300 uppercase tracking-wider flex items-center space-x-2">
          <Terminal className="w-4 h-4 text-cyber-cyan" />
          <span>Test Suite Executed Against All Agent Proposals ({testCases.length} Tests)</span>
        </h3>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {testCases.map((tc) => (
            <div key={tc.id} className="p-3 rounded-lg bg-space-900 border border-white/5 space-y-1">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-white">{tc.name}</span>
                <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-space-800 text-gray-400">
                  {tc.category}
                </span>
              </div>
              <div className="text-[11px] font-mono text-gray-400 truncate">
                Expected: <span className="text-cyber-cyan">{tc.expected_output}</span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Proposal vs Execution Matrix */}
      <div className="glass-panel rounded-xl overflow-hidden">
        <div className="p-4 border-b border-white/10 flex items-center justify-between">
          <h3 className="text-xs font-mono text-gray-300 uppercase tracking-wider">
            Verification Test Execution Matrix
          </h3>
          <span className="text-xs font-mono text-gray-500">Live Process Telemetry</span>
        </div>

        <div className="divide-y divide-white/5">
          {proposals.map((p) => {
            const config = AGENT_CONFIGS[p.agent_id] || AGENT_CONFIGS.VALIDATOR;
            const pExecutions = executions.filter((e) => e.proposal_id === p.id);

            return (
              <div key={p.id} className="p-5 space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div className="flex items-center space-x-3">
                    <span
                      className="text-xs font-mono px-2 py-0.5 rounded font-bold"
                      style={{ backgroundColor: `${config.color}20`, color: config.color, border: `1px solid ${config.color}40` }}
                    >
                      {p.agent_name}
                    </span>
                    <span className="text-xs font-semibold text-white">{p.title}</span>
                  </div>

                  <div className="flex items-center space-x-4 text-xs font-mono">
                    <span className="text-gray-400">
                      Pass Rate:{' '}
                      <strong className={p.test_pass_rate === 100 ? 'text-emerald-400' : 'text-amber-400'}>
                        {p.test_pass_rate}%
                      </strong>
                    </span>
                    <span className="text-gray-400">
                      Latency: <strong className="text-white">{p.execution_time_ms} ms</strong>
                    </span>
                    <span className="text-gray-400">
                      Score: <strong className="text-cyber-cyan font-bold">{p.final_evidence_score}</strong>
                    </span>
                  </div>
                </div>

                {/* Individual Test Cards */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  {pExecutions.map((exec) => {
                    const matchedTc = testCases.find((tc) => tc.id === exec.test_case_id);
                    const isPassed = exec.status === 'PASSED';

                    return (
                      <div
                        key={exec.id}
                        className={`p-3 rounded-lg border text-xs font-mono space-y-1.5 ${
                          isPassed
                            ? 'bg-space-900/60 border-emerald-500/20'
                            : 'bg-red-950/20 border-red-500/40'
                        }`}
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-white truncate">{matchedTc?.name || 'Unit Test'}</span>
                          <span
                            className={`px-1.5 py-0.2 rounded text-[10px] font-bold ${
                              isPassed
                                ? 'bg-emerald-500/20 text-emerald-400'
                                : 'bg-red-500/20 text-red-400'
                            }`}
                          >
                            {exec.status}
                          </span>
                        </div>

                        <div className="text-[11px] text-gray-400">
                          Output: <span className="text-gray-200">{exec.actual_output || 'None'}</span>
                        </div>

                        <div className="flex items-center justify-between text-[10px] text-gray-500 pt-1 border-t border-white/5">
                          <span>{exec.execution_time_ms} ms</span>
                          <span>{exec.memory_usage_kb} KB</span>
                        </div>

                        {exec.error_message && (
                          <div className="text-[10px] text-red-400 bg-red-950/40 p-1.5 rounded border border-red-500/20 truncate">
                            {exec.error_message}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>

                {/* Autopsy Report if present */}
                {p.autopsy_report && (
                  <div className="p-3 rounded-lg bg-amber-950/20 border border-amber-500/30 text-xs font-mono text-amber-300">
                    <span className="font-bold uppercase tracking-wider block mb-1">
                      Automated Failure Autopsy:
                    </span>
                    <span className="text-gray-300">{p.autopsy_report}</span>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};
