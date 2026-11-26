import React from 'react';
import { Cpu, ShieldCheck, Zap, Sparkles, AlertTriangle } from 'lucide-react';
import { AGENT_CONFIGS } from '../constants';

export const PersonasView: React.FC = () => {
  const personas = Object.entries(AGENT_CONFIGS);

  return (
    <div className="max-w-6xl mx-auto px-4 py-8 space-y-6">
      {/* Header */}
      <div>
        <div className="flex items-center space-x-2 text-xs font-mono text-cyber-violet">
          <Cpu className="w-4 h-4" />
          <span>MULTI-AGENT INTELLIGENCE ARCHITECTURE</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-white mt-1">Autonomous Agent Personas</h1>
        <p className="text-xs text-gray-400 mt-1">
          DIVERGE AI deploys 5 specialized agent personas with unique biases, instructions, and audit heuristics.
        </p>
      </div>

      {/* Grid of Personas */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {personas.map(([key, p]) => (
          <div
            key={key}
            className="glass-panel p-6 rounded-xl border border-white/10 hover:border-white/20 transition-all space-y-4"
          >
            <div className="flex items-center justify-between">
              <div
                className="w-10 h-10 rounded-xl flex items-center justify-center font-mono font-bold text-sm"
                style={{ backgroundColor: `${p.color}20`, color: p.color, border: `1px solid ${p.color}50` }}
              >
                {p.badge}
              </div>
              <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-space-850 text-gray-400 border border-white/5">
                ACTIVE COGNITION
              </span>
            </div>

            <div>
              <h3 className="text-base font-bold text-white">{p.name}</h3>
              <p className="text-xs text-cyber-cyan font-mono mt-0.5">{p.title}</p>
            </div>

            <p className="text-xs text-gray-300 leading-relaxed font-sans bg-space-900/60 p-3 rounded-lg border border-white/5">
              {p.desc}
            </p>

            <div className="pt-2 border-t border-white/5 text-[10px] font-mono text-gray-400 flex items-center justify-between">
              <span>SPECIALIZATION:</span>
              <span className="text-white font-bold">{key}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
