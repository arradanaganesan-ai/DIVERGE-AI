import React, { useEffect, useState } from 'react';
import { api } from '../services/api';
import { SystemStats, AnalysisRun } from '../types';
import { AgentArena3D } from '../components/3d/AgentArena3D';
import { 
  Activity, Play, CheckCircle2, ShieldAlert, Cpu, 
  Clock, ArrowRight, BarChart3, Database 
} from 'lucide-react';

interface DashboardViewProps {
  onNewAnalysis: () => void;
  onOpenRun: (run: AnalysisRun) => void;
}

export const DashboardView: React.FC<DashboardViewProps> = ({ onNewAnalysis, onOpenRun }) => {
  const [stats, setStats] = useState<SystemStats | null>(null);
  const [runs, setRuns] = useState<AnalysisRun[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadData() {
      try {
        const [statsData, runsData] = await Promise.all([
          api.getStats(),
          api.getRuns()
        ]);
        setStats(statsData);
        setRuns(runsData);
      } catch (err) {
        console.error('Failed to load dashboard data', err);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  return (
    <div className="max-w-7xl mx-auto px-4 py-8 space-y-8">
      {/* Header bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2 text-xs font-mono text-cyber-cyan">
            <Activity className="w-4 h-4 animate-pulse" />
            <span>AI COMMAND CENTRE & TELEMETRY</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-white mt-1">Operational Overview</h1>
          <p className="text-xs text-gray-400 mt-1">Multi-agent verification telemetry and verifiable evidence audit.</p>
        </div>

        <button
          onClick={onNewAnalysis}
          className="flex items-center space-x-2 px-4 py-2.5 rounded-lg bg-gradient-to-r from-cyber-violet to-cyber-cyan text-white text-xs font-semibold hover:opacity-90 shadow-glow-violet transition-all active:scale-95 self-start md:self-auto"
        >
          <Play className="w-3.5 h-3.5 fill-current" />
          <span>Start New Analysis</span>
        </button>
      </div>

      {/* Metrics Row */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
        <div className="glass-panel p-4 rounded-xl">
          <span className="text-[10px] font-mono text-gray-400 uppercase">Total Runs</span>
          <p className="text-2xl font-mono font-bold text-white mt-1">{stats?.total_runs ?? 0}</p>
        </div>
        <div className="glass-panel p-4 rounded-xl">
          <span className="text-[10px] font-mono text-gray-400 uppercase">Agents Active</span>
          <p className="text-2xl font-mono font-bold text-cyber-violet mt-1">{stats?.total_agents_activated ?? 0}</p>
        </div>
        <div className="glass-panel p-4 rounded-xl">
          <span className="text-[10px] font-mono text-gray-400 uppercase">Solutions Built</span>
          <p className="text-2xl font-mono font-bold text-cyber-cyan mt-1">{stats?.total_solutions_generated ?? 0}</p>
        </div>
        <div className="glass-panel p-4 rounded-xl">
          <span className="text-[10px] font-mono text-gray-400 uppercase">Tests Executed</span>
          <p className="text-2xl font-mono font-bold text-gray-200 mt-1">{stats?.total_tests_executed ?? 0}</p>
        </div>
        <div className="glass-panel p-4 rounded-xl">
          <span className="text-[10px] font-mono text-gray-400 uppercase">Verified Winners</span>
          <p className="text-2xl font-mono font-bold text-cyber-gold mt-1">{stats?.verified_winners ?? 0}</p>
        </div>
        <div className="glass-panel p-4 rounded-xl">
          <span className="text-[10px] font-mono text-gray-400 uppercase">Avg Evidence Score</span>
          <p className="text-2xl font-mono font-bold text-emerald-400 mt-1">{stats ? stats.average_evidence_score : '—'}<span className="text-xs text-gray-500 font-normal">/100</span></p>
        </div>
      </div>

      {/* 3D Visualization & Quick Actions */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <AgentArena3D />
        </div>

        {/* Phase Breakdown Card */}
        <div className="glass-panel p-6 rounded-xl space-y-4 flex flex-col justify-between">
          <div>
            <h3 className="text-sm font-bold text-white uppercase tracking-wider flex items-center space-x-2">
              <Cpu className="w-4 h-4 text-cyber-cyan" />
              <span>Pipeline Architecture</span>
            </h3>
            <p className="text-xs text-gray-400 mt-1">How DIVERGE AI ensures verified correctness.</p>

            <div className="mt-4 space-y-3">
              <div className="p-3 rounded-lg bg-space-850/80 border border-cyber-violet/20">
                <span className="text-[10px] font-mono text-cyber-violet uppercase font-semibold">01. Diverge</span>
                <p className="text-xs text-gray-300 mt-0.5">Independent agents synthesize unique approaches with zero shared state.</p>
              </div>
              <div className="p-3 rounded-lg bg-space-850/80 border border-cyber-magenta/20">
                <span className="text-[10px] font-mono text-cyber-magenta uppercase font-semibold">02. Challenge</span>
                <p className="text-xs text-gray-300 mt-0.5">Automated cross-examination flags quadratic bugs, security holes, and false assumptions.</p>
              </div>
              <div className="p-3 rounded-lg bg-space-850/80 border border-cyber-cyan/20">
                <span className="text-[10px] font-mono text-cyber-cyan uppercase font-semibold">03. Converge</span>
                <p className="text-xs text-gray-300 mt-0.5">Subprocess sandbox executions collect empirical runtime metrics to declare a winner.</p>
              </div>
            </div>
          </div>

          <button
            onClick={onNewAnalysis}
            className="w-full py-2.5 rounded-lg bg-space-800 hover:bg-space-700 text-xs font-semibold text-white border border-white/10 flex items-center justify-center space-x-2 transition-colors"
          >
            <span>Submit Problem to Cluster</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Recent Analysis Runs */}
      <div className="glass-panel rounded-xl p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-bold text-white uppercase tracking-wider flex items-center space-x-2">
            <Database className="w-4 h-4 text-cyber-cyan" />
            <span>Recent Verification Runs</span>
          </h3>
          <span className="text-xs font-mono text-gray-500">{runs.length} recorded</span>
        </div>

        {runs.length === 0 ? (
          <div className="text-center py-10 text-gray-500 text-xs">
            No analysis runs recorded yet. Click &quot;Start New Analysis&quot; above to begin.
          </div>
        ) : (
          <div className="divide-y divide-white/5">
            {runs.slice(0, 5).map((run) => (
              <div 
                key={run.id}
                onClick={() => onOpenRun(run)}
                className="py-3 flex items-center justify-between hover:bg-space-850/50 px-2 rounded-lg cursor-pointer transition-colors"
              >
                <div className="space-y-0.5">
                  <div className="flex items-center space-x-2">
                    <span className="text-xs font-semibold text-white">{run.problem_title}</span>
                    <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-space-800 text-gray-400 border border-white/5">
                      {run.domain}
                    </span>
                  </div>
                  <p className="text-[11px] text-gray-400 line-clamp-1 max-w-xl">{run.problem_description}</p>
                </div>

                <div className="flex items-center space-x-4">
                  <span className={`text-[10px] font-mono px-2 py-0.5 rounded ${
                    run.winner_status === 'VERIFIED WINNER' 
                      ? 'bg-cyber-gold/20 text-cyber-gold border border-cyber-gold/40' 
                      : 'bg-space-800 text-gray-300'
                  }`}>
                    {run.winner_status}
                  </span>
                  <ArrowRight className="w-4 h-4 text-gray-500" />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
