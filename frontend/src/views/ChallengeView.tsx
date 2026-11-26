import React, { useState } from 'react';
import { AnalysisRun, Challenge } from '../types';
import { ShieldAlert, Zap, AlertTriangle, CheckCircle2, XCircle, ArrowRight, ShieldCheck } from 'lucide-react';
import { AGENT_CONFIGS } from '../constants';

interface ChallengeViewProps {
  run: AnalysisRun;
}

export const ChallengeView: React.FC<ChallengeViewProps> = ({ run }) => {
  const [filterSeverity, setFilterSeverity] = useState<string>('ALL');
  const challenges = run.challenges || [];

  const filteredChallenges = filterSeverity === 'ALL'
    ? challenges
    : challenges.filter((c) => c.severity === filterSeverity);

  return (
    <div className="max-w-6xl mx-auto px-4 py-8 space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2 text-xs font-mono text-cyber-magenta">
            <ShieldAlert className="w-4 h-4" />
            <span>PHASE 2: ADVERSARIAL CROSS-EXAMINATION & CHALLENGE ARENA</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-white mt-1">Challenge & Debate Room</h1>
          <p className="text-xs text-gray-400 mt-1">
            Agents dissect competing code proposals to expose hidden bottlenecks, invalid assumptions, and security risks.
          </p>
        </div>

        {/* Severity filter tabs */}
        <div className="flex items-center space-x-1 bg-space-900 p-1 rounded-lg border border-white/10 text-xs font-mono">
          {['ALL', 'CRITICAL', 'MAJOR', 'MINOR'].map((sev) => (
            <button
              key={sev}
              onClick={() => setFilterSeverity(sev)}
              className={`px-3 py-1 rounded-md transition-all ${
                filterSeverity === sev
                  ? 'bg-space-800 text-white font-bold border border-white/20'
                  : 'text-gray-400 hover:text-white'
              }`}
            >
              {sev}
            </button>
          ))}
        </div>
      </div>

      {/* Challenge Cards Feed */}
      <div className="space-y-4">
        {filteredChallenges.map((c) => {
          const challenger = AGENT_CONFIGS[c.challenger_agent_id] || {
            name: c.challenger_agent_id === 'RED_TEAM' ? 'Red Team' : c.challenger_agent_id,
            color: '#ec4899',
            badge: 'AUDIT'
          };
          
          return (
            <div
              key={c.id}
              className={`glass-panel p-5 rounded-xl border transition-all space-y-4 ${
                c.severity === 'CRITICAL'
                  ? 'border-red-500/40 hover:border-red-500/70'
                  : c.severity === 'MAJOR'
                  ? 'border-amber-500/30 hover:border-amber-500/60'
                  : 'border-white/10 hover:border-white/20'
              }`}
            >
              {/* Challenge Top Line */}
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-white/5 pb-3">
                <div className="flex items-center space-x-3">
                  <div
                    className="text-[10px] font-mono px-2 py-0.5 rounded font-bold"
                    style={{ backgroundColor: `${challenger.color}20`, color: challenger.color, border: `1px solid ${challenger.color}50` }}
                  >
                    CHALLENGER: {challenger.name}
                  </div>
                  <ArrowRight className="w-3.5 h-3.5 text-gray-500" />
                  <span className="text-xs font-mono text-gray-400">TARGET PROPOSAL</span>
                </div>

                <div className="flex items-center space-x-3 text-xs font-mono">
                  <span
                    className={`px-2 py-0.5 rounded font-bold ${
                      c.severity === 'CRITICAL'
                        ? 'bg-red-500/20 text-red-400 border border-red-500/40'
                        : c.severity === 'MAJOR'
                        ? 'bg-amber-500/20 text-amber-400 border border-amber-500/40'
                        : 'bg-blue-500/20 text-blue-400 border border-blue-500/40'
                    }`}
                  >
                    {c.severity}
                  </span>
                  <span className="text-gray-400">CATEGORY: <strong className="text-white">{c.category}</strong></span>
                  <span className={`px-2 py-0.5 rounded ${
                    c.status === 'UNRESOLVED'
                      ? 'bg-red-500/20 text-red-300 border border-red-500/40'
                      : 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/40'
                  }`}>
                    {c.status === 'DISPROVED' ? 'DISPROVED BY EVIDENCE' : c.status}
                  </span>
                </div>
              </div>

              {/* Identified Issue & Argument */}
              <div className="space-y-2">
                <h3 className="text-sm font-bold text-white flex items-center space-x-2">
                  <AlertTriangle className="w-4 h-4 text-amber-400" />
                  <span>{c.issue_description}</span>
                </h3>
                <p className="text-xs text-gray-300 leading-relaxed font-sans bg-space-900/60 p-3 rounded-lg border border-white/5">
                  {c.supporting_argument}
                </p>
              </div>

              {/* Empirical Test Demanded */}
              {c.test_required && (
                <div className="p-2.5 rounded-lg bg-space-950 border border-cyber-cyan/20 flex items-start space-x-2 text-xs font-mono text-cyber-cyan">
                  <span className="font-bold uppercase tracking-wider">DEMANDED EVIDENCE TEST:</span>
                  <span className="text-gray-300">{c.test_required}</span>
                </div>
              )}

              {/* Proposal Owner Counter-Argument */}
              {c.response_from_owner && (
                <div className="p-3 rounded-lg bg-space-850 border border-white/5 space-y-1">
                  <span className="text-[10px] font-mono text-gray-400 uppercase tracking-widest block">
                    Owner Response & Defense:
                  </span>
                  <p className="text-xs text-gray-300 italic font-sans">
                    &quot;{c.response_from_owner}&quot;
                  </p>
                </div>
              )}

              {/* Penalty Impact */}
              <div className="text-right text-[11px] font-mono text-gray-400">
                {c.score_penalty > 0 ? (
                  <>Score Penalty Assessed: <span className="text-red-400 font-bold">-{c.score_penalty} pts</span>
                  <span className="text-gray-600"> (unresolved — evidence did not refute it)</span></>
                ) : (
                  <>Score Penalty: <span className="text-emerald-400 font-bold">0 pts</span>
                  <span className="text-gray-600"> (demanded test PASSED — challenge disproved)</span></>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
