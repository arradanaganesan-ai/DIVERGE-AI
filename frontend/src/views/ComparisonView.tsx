import React, { useState } from 'react';
import { AnalysisRun, Proposal } from '../types';
import { GitCompare, Check, X, ShieldAlert, Cpu, Trophy, ArrowRight } from 'lucide-react';
import { AGENT_CONFIGS } from '../constants';
import { ResponsiveContainer, RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, Radar } from 'recharts';

interface ComparisonViewProps {
  run: AnalysisRun;
}

export const ComparisonView: React.FC<ComparisonViewProps> = ({ run }) => {
  const proposals = run.proposals || [];
  const [selectedId, setSelectedId] = useState<string>(proposals[0]?.id || '');

  // Radar Data for visual dimension comparison
  const radarData = [
    { dimension: 'Correctness', ...Object.fromEntries(proposals.map(p => [p.agent_id, p.functional_correctness])) },
    { dimension: 'Coverage', ...Object.fromEntries(proposals.map(p => [p.agent_id, p.test_coverage])) },
    { dimension: 'Performance', ...Object.fromEntries(proposals.map(p => [p.agent_id, p.performance_score])) },
    { dimension: 'Reliability', ...Object.fromEntries(proposals.map(p => [p.agent_id, p.reliability_score])) },
    { dimension: 'Security', ...Object.fromEntries(proposals.map(p => [p.agent_id, p.security_risk_score])) },
    { dimension: 'Maintainability', ...Object.fromEntries(proposals.map(p => [p.agent_id, p.maintainability_score])) }
  ];

  return (
    <div className="max-w-7xl mx-auto px-4 py-8 space-y-6">
      {/* Header */}
      <div>
        <div className="flex items-center space-x-2 text-xs font-mono text-cyber-cyan">
          <GitCompare className="w-4 h-4" />
          <span>EVALUATION STUDIO</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-white mt-1">Multi-Solution Comparison Studio</h1>
        <p className="text-xs text-gray-400 mt-1">
          Side-by-side evidence matrix and multi-dimensional radar comparison of all competing proposals.
        </p>
      </div>

      {/* Side-by-side Matrix */}
      <div className="glass-panel rounded-xl overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-white/10 bg-space-900/80 font-mono text-gray-400 uppercase text-[10px] tracking-wider">
              <th className="p-4">Agent Candidate</th>
              <th className="p-4">Core Approach</th>
              <th className="p-4 text-center">Test Pass Rate</th>
              <th className="p-4 text-center">Execution Time</th>
              <th className="p-4 text-center">Confidence</th>
              <th className="p-4 text-center">Evidence Score</th>
              <th className="p-4 text-right">Verdict</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/5 font-sans">
            {proposals.map((p) => {
              const config = AGENT_CONFIGS[p.agent_id] || AGENT_CONFIGS.VALIDATOR;
              return (
                <tr
                  key={p.id}
                  className={`hover:bg-space-850/50 transition-colors ${
                    p.is_winner ? 'bg-cyber-gold/5 border-l-2 border-cyber-gold' : ''
                  }`}
                >
                  <td className="p-4">
                    <div className="flex items-center space-x-2.5">
                      <div
                        className="w-7 h-7 rounded-md flex items-center justify-center font-mono font-bold text-[10px]"
                        style={{ backgroundColor: `${config.color}20`, color: config.color, border: `1px solid ${config.color}40` }}
                      >
                        {config.badge}
                      </div>
                      <div>
                        <span className="font-bold text-white block">
                          {run.blind_mode ? `Candidate-${p.agent_id.substring(0, 3)}` : p.agent_name}
                        </span>
                        <span className="text-[10px] text-gray-400 font-mono">{p.title}</span>
                      </div>
                    </div>
                  </td>

                  <td className="p-4 max-w-xs text-gray-300 text-xs line-clamp-2">
                    {p.approach}
                  </td>

                  <td className="p-4 text-center font-mono font-bold">
                    <span className={p.test_pass_rate === 100 ? 'text-emerald-400' : 'text-amber-400'}>
                      {p.test_pass_rate}%
                    </span>
                  </td>

                  <td className="p-4 text-center font-mono text-gray-300">
                    {p.execution_time_ms} ms
                  </td>

                  <td className="p-4 text-center font-mono text-gray-400">
                    {Math.round(p.subjective_confidence * 100)}%
                  </td>

                  <td className="p-4 text-center font-mono font-bold text-cyber-cyan text-sm">
                    {p.final_evidence_score}
                  </td>

                  <td className="p-4 text-right font-mono">
                    {p.is_winner ? (
                      <span className="inline-flex items-center space-x-1 px-2.5 py-1 rounded bg-cyber-gold/20 text-cyber-gold border border-cyber-gold/40 text-[10px] font-bold shadow-glow-gold">
                        <Trophy className="w-3 h-3" />
                        <span>WINNER</span>
                      </span>
                    ) : (
                      <span className="text-gray-500 text-[10px]">Ranked #{proposals.indexOf(p) + 1}</span>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Multi-Dimensional Radar Chart */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="glass-panel p-6 rounded-xl space-y-4">
          <h3 className="text-xs font-mono text-gray-300 uppercase tracking-wider flex items-center space-x-2">
            <Cpu className="w-4 h-4 text-cyber-violet" />
            <span>Multi-Dimensional Verification Radar</span>
          </h3>

          <div className="h-[320px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <RadarChart data={radarData}>
                <PolarGrid stroke="#1e295d" />
                <PolarAngleAxis dataKey="dimension" stroke="#9ca3af" tick={{ fill: '#9ca3af', fontSize: 11 }} />
                <PolarRadiusAxis stroke="#1e295d" />
                <Radar name="Architect" dataKey="ARCHITECT" stroke="#8b5cf6" fill="#8b5cf6" fillOpacity={0.15} />
                <Radar name="Optimizer" dataKey="OPTIMIZER" stroke="#06b6d4" fill="#06b6d4" fillOpacity={0.15} />
                <Radar name="Validator" dataKey="VALIDATOR" stroke="#10b981" fill="#10b981" fillOpacity={0.25} />
              </RadarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Confidence vs Evidence Gap */}
        <div className="glass-panel p-6 rounded-xl space-y-4 flex flex-col justify-between">
          <div>
            <h3 className="text-xs font-mono text-gray-300 uppercase tracking-wider flex items-center space-x-2">
              <ShieldAlert className="w-4 h-4 text-cyber-magenta" />
              <span>Subjective Confidence vs Empirical Evidence Gap</span>
            </h3>
            <p className="text-xs text-gray-400 mt-1">
              DIVERGE AI prioritizes measurable evidence over model self-assurance.
            </p>

            <div className="mt-4 space-y-3">
              {proposals.map((p) => {
                const confPercent = Math.round(p.subjective_confidence * 100);
                const evidScore = Math.round(p.final_evidence_score);
                const gap = evidScore - confPercent;

                return (
                  <div key={p.id} className="space-y-1">
                    <div className="flex items-center justify-between text-xs font-mono">
                      <span className="text-white font-semibold">{p.agent_name}</span>
                      <span className="text-gray-400">
                        Confidence: <strong className="text-gray-200">{confPercent}%</strong> | Evidence:{' '}
                        <strong className="text-cyber-cyan">{evidScore}pts</strong>
                      </span>
                    </div>

                    <div className="w-full bg-space-900 rounded-full h-2 overflow-hidden flex">
                      <div
                        className="bg-gray-600 h-full"
                        style={{ width: `${confPercent}%` }}
                      ></div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="p-3 rounded-lg bg-space-850 border border-white/5 text-xs text-gray-400">
            <strong>Key Finding:</strong> Agents displaying high confidence may still harbor linear bottlenecks. Empirical test verification successfully filtered unverified assumptions.
          </div>
        </div>
      </div>
    </div>
  );
};
