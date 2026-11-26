import React, { useState } from 'react';
import { AnalysisRun, Proposal } from '../types';
import { AgentArena3D } from '../components/3d/AgentArena3D';
import { Users, Code2, AlertTriangle, ShieldCheck, Check, Sparkles, ChevronRight } from 'lucide-react';
import { AGENT_CONFIGS } from '../constants';

interface ArenaViewProps {
  run: AnalysisRun;
}

export const ArenaView: React.FC<ArenaViewProps> = ({ run }) => {
  const [selectedAgentId, setSelectedAgentId] = useState<string>('VALIDATOR');
  const proposals = run.proposals || [];

  const activeProposal = proposals.find((p) => p.agent_id === selectedAgentId) || proposals[0];
  const agentMeta = AGENT_CONFIGS[selectedAgentId] || AGENT_CONFIGS.VALIDATOR;

  return (
    <div className="max-w-7xl mx-auto px-4 py-8 space-y-6">
      {/* Title */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2 text-xs font-mono text-cyber-cyan">
            <Users className="w-4 h-4" />
            <span>PHASE 1: DIVERGENCE & INDEPENDENT PROPOSALS</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-white mt-1">Autonomous Agent Arena</h1>
          <p className="text-xs text-gray-400 mt-1">
            Agents generate independent proposals with zero cross-exposure. Select any agent node to inspect its architecture.
          </p>
        </div>

        <div className="flex items-center space-x-2 text-xs font-mono bg-space-850 px-3 py-1.5 rounded-lg border border-white/10">
          <span className="text-gray-400">ISOLATION STATUS:</span>
          <span className="text-emerald-400 font-bold">ENFORCED (ISOLATED CONTEXTS)</span>
        </div>
      </div>

      {/* 3D Visualizer + Agent Selector */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 h-[420px]">
          <AgentArena3D
            activeAgentId={selectedAgentId}
            onSelectAgent={(id) => setSelectedAgentId(id)}
          />
        </div>

        {/* Agent Roster List */}
        <div className="lg:col-span-5 flex flex-col space-y-2 justify-center">
          {proposals.map((p) => {
            const isSelected = p.agent_id === selectedAgentId;
            const config = AGENT_CONFIGS[p.agent_id] || AGENT_CONFIGS.VALIDATOR;
            return (
              <div
                key={p.id}
                role="button"
                tabIndex={0}
                aria-pressed={isSelected}
                onClick={() => setSelectedAgentId(p.agent_id)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    setSelectedAgentId(p.agent_id);
                  }
                }}
                className={`p-3.5 rounded-xl border cursor-pointer transition-all flex items-center justify-between ${
                  isSelected
                    ? 'glass-panel-glow border-cyber-violet bg-space-800/80 shadow-glow-violet'
                    : 'glass-panel border-white/5 hover:border-white/20 bg-space-900/60'
                }`}
              >
                <div className="flex items-center space-x-3">
                  <div
                    className="w-8 h-8 rounded-lg flex items-center justify-center font-mono font-bold text-xs"
                    style={{ backgroundColor: `${config.color}20`, color: config.color, border: `1px solid ${config.color}50` }}
                  >
                    {config.badge}
                  </div>
                  <div>
                    <div className="flex items-center space-x-2">
                      <span className="text-xs font-bold text-white">
                        {run.blind_mode ? `Candidate-${p.agent_id.substring(0, 3)}` : p.agent_name}
                      </span>
                      {p.is_winner && (
                        <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-cyber-gold/20 text-cyber-gold border border-cyber-gold/40">
                          WINNER
                        </span>
                      )}
                    </div>
                    <p className="text-[11px] text-gray-400 line-clamp-1">{p.title}</p>
                  </div>
                </div>

                <div className="text-right">
                  <span className="text-xs font-mono font-bold text-cyber-cyan">{p.final_evidence_score}</span>
                  <span className="text-[10px] text-gray-500 font-mono block">pts</span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Selected Proposal Detail Card */}
      {activeProposal && (
        <div className="glass-panel rounded-xl p-6 space-y-6">
          <div className="flex flex-col md:flex-row md:items-center justify-between pb-4 border-b border-white/10 gap-3">
            <div>
              <div className="flex items-center space-x-2">
                <span
                  className="text-xs font-mono px-2 py-0.5 rounded font-bold"
                  style={{ backgroundColor: `${agentMeta.color}20`, color: agentMeta.color, border: `1px solid ${agentMeta.color}40` }}
                >
                  {agentMeta.name}
                </span>
                <span className="text-xs text-gray-400 font-mono">{agentMeta.title}</span>
              </div>
              <h2 className="text-lg font-bold text-white mt-1">{activeProposal.title}</h2>
            </div>

            <div className="flex items-center space-x-3">
              <div className="text-right">
                <span className="text-[10px] font-mono text-gray-400 uppercase block">Subjective Confidence</span>
                <span className="text-sm font-mono text-gray-300">
                  {Math.round(activeProposal.subjective_confidence * 100)}%
                </span>
              </div>
              <div className="text-right">
                <span className="text-[10px] font-mono text-gray-400 uppercase block">Evidence Score</span>
                <span className="text-sm font-mono font-bold text-cyber-cyan">
                  {activeProposal.final_evidence_score}/100
                </span>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* Approach & Assumptions */}
            <div className="space-y-4">
              <div>
                <h4 className="text-xs font-mono text-gray-400 uppercase tracking-wider mb-1">Architectural Approach</h4>
                <p className="text-xs text-gray-200 leading-relaxed font-sans bg-space-900/80 p-3 rounded-lg border border-white/5">
                  {activeProposal.approach}
                </p>
              </div>

              <div>
                <h4 className="text-xs font-mono text-gray-400 uppercase tracking-wider mb-1">Stated Assumptions</h4>
                <ul className="space-y-1">
                  {activeProposal.assumptions.map((a, i) => (
                    <li key={i} className="text-xs text-gray-300 flex items-start space-x-2">
                      <span className="text-cyber-cyan">•</span>
                      <span>{a}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div>
                <h4 className="text-xs font-mono text-gray-400 uppercase tracking-wider mb-1">Identified Inherent Risks</h4>
                <ul className="space-y-1">
                  {activeProposal.risks.map((r, i) => (
                    <li key={i} className="text-xs text-amber-300/80 flex items-start space-x-2">
                      <span className="text-amber-400">▲</span>
                      <span>{r}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>

            {/* Generated Code Implementation */}
            <div>
              <div className="flex items-center justify-between mb-1">
                <h4 className="text-xs font-mono text-gray-400 uppercase tracking-wider">Independent Code Proposal</h4>
                <span className="text-[10px] font-mono text-cyber-violet">Python 3.12 Sandboxed</span>
              </div>
              <pre className="p-4 rounded-lg bg-space-950 border border-white/10 text-xs font-mono text-gray-300 overflow-x-auto max-h-[340px] leading-relaxed">
                {activeProposal.code_implementation}
              </pre>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
