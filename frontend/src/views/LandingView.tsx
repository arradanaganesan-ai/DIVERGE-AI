import React from 'react';
import { Hero3DCanvas } from '../components/3d/Hero3DCanvas';
import { ArrowRight, ShieldCheck, Zap, GitBranch, Terminal, Award } from 'lucide-react';

interface LandingViewProps {
  onStart: () => void;
  onExplore: () => void;
}

export const LandingView: React.FC<LandingViewProps> = ({ onStart, onExplore }) => {
  return (
    <div className="relative overflow-hidden">
      {/* Hero Section */}
      <section className="relative min-h-[82vh] flex items-center justify-center pt-8 pb-16 px-4">
        <div className="absolute inset-0 pointer-events-none">
          <Hero3DCanvas />
        </div>

        <div className="relative z-10 max-w-4xl mx-auto text-center space-y-6">
          <div className="inline-flex items-center space-x-2 px-3 py-1 rounded-full bg-space-850/80 border border-cyber-cyan/30 text-xs font-mono text-cyber-cyan backdrop-blur-md">
            <span className="w-2 h-2 rounded-full bg-cyber-cyan animate-pulse"></span>
            <span>NEXT-GENERATION MULTI-AGENT VERIFICATION PLATFORM</span>
          </div>

          <h1 className="text-4xl sm:text-6xl md:text-7xl font-extrabold tracking-tight text-white uppercase leading-[1.1]">
            One Problem. <br />
            <span className="text-transparent bg-clip-text bg-gradient-to-r from-cyber-cyan via-cyber-violet to-cyber-magenta">
              Many Minds.
            </span> <br />
            One Verified Winner.
          </h1>

          <p className="max-w-2xl mx-auto text-base sm:text-lg text-gray-300 font-light leading-relaxed">
            Let independent AI agents compete, challenge assumptions, and prove which solution actually works inside a sandboxed verification environment.
          </p>

          <div className="flex flex-wrap items-center justify-center gap-4 pt-4">
            <button
              onClick={onStart}
              className="flex items-center space-x-2 px-6 py-3 rounded-xl bg-gradient-to-r from-cyber-violet to-cyber-cyan text-white font-semibold text-sm hover:opacity-90 shadow-glow-violet transition-all active:scale-95"
            >
              <span>Launch Command Centre</span>
              <ArrowRight className="w-4 h-4" />
            </button>
            <button
              onClick={onExplore}
              className="flex items-center space-x-2 px-6 py-3 rounded-xl glass-panel text-gray-300 hover:text-white font-semibold text-sm hover:border-cyber-cyan/50 transition-all active:scale-95"
            >
              <span>Explore How It Works</span>
            </button>
          </div>
        </div>
      </section>

      {/* 3-Phase Central Philosophy */}
      <section className="max-w-6xl mx-auto px-4 py-16 border-t border-white/5">
        <div className="text-center mb-12">
          <p className="text-xs font-mono text-cyber-cyan tracking-widest uppercase">The Central Verification Paradigm</p>
          <h2 className="text-2xl sm:text-3xl font-bold text-white mt-2">DIVERGE. CHALLENGE. CONVERGE.</h2>
          <p className="text-sm text-gray-400 mt-2 max-w-xl mx-auto">
            Traditional AI gives one opinion without verification. DIVERGE AI generates competing paradigms, exposes hidden risks, and measures empirical evidence.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {/* Phase 1: Diverge */}
          <div className="glass-panel p-6 rounded-xl relative overflow-hidden group hover:border-cyber-violet/50 transition-all">
            <div className="w-10 h-10 rounded-lg bg-cyber-violet/10 border border-cyber-violet/30 flex items-center justify-center text-cyber-violet mb-4">
              <GitBranch className="w-5 h-5" />
            </div>
            <span className="text-[10px] font-mono text-cyber-violet tracking-widest uppercase">Phase 01</span>
            <h3 className="text-lg font-bold text-white mt-1">DIVERGE</h3>
            <p className="text-xs text-gray-400 mt-2 leading-relaxed">
              Multiple independent AI agents with distinct personas generate proposals in strictly isolated contexts. No cross-proposal exposure is allowed.
            </p>
          </div>

          {/* Phase 2: Challenge */}
          <div className="glass-panel p-6 rounded-xl relative overflow-hidden group hover:border-cyber-magenta/50 transition-all">
            <div className="w-10 h-10 rounded-lg bg-cyber-magenta/10 border border-cyber-magenta/30 flex items-center justify-center text-cyber-magenta mb-4">
              <Zap className="w-5 h-5" />
            </div>
            <span className="text-[10px] font-mono text-cyber-magenta tracking-widest uppercase">Phase 02</span>
            <h3 className="text-lg font-bold text-white mt-1">CHALLENGE</h3>
            <p className="text-xs text-gray-400 mt-2 leading-relaxed">
              Agents cross-examine competing proposals. They uncover algorithmic bottlenecks, security vulnerabilities, edge-case risks, and flawed assumptions.
            </p>
          </div>

          {/* Phase 3: Converge */}
          <div className="glass-panel p-6 rounded-xl relative overflow-hidden group hover:border-cyber-cyan/50 transition-all">
            <div className="w-10 h-10 rounded-lg bg-cyber-cyan/10 border border-cyber-cyan/30 flex items-center justify-center text-cyber-cyan mb-4">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <span className="text-[10px] font-mono text-cyber-cyan tracking-widest uppercase">Phase 03</span>
            <h3 className="text-lg font-bold text-white mt-1">CONVERGE</h3>
            <p className="text-xs text-gray-400 mt-2 leading-relaxed">
              Real code executes in an isolated sandbox. Unit tests and adversarial stress tests measure runtime and correctness to mathematically determine the winner.
            </p>
          </div>
        </div>
      </section>
    </div>
  );
};
