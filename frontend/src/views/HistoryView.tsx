import React, { useEffect, useState } from 'react';
import { api } from '../services/api';
import { AnalysisRun } from '../types';
import { History, ArrowRight, Database, Trophy, Calendar } from 'lucide-react';

interface HistoryViewProps {
  onOpenRun: (run: AnalysisRun) => void;
  onNewAnalysis: () => void;
}

export const HistoryView: React.FC<HistoryViewProps> = ({ onOpenRun, onNewAnalysis }) => {
  const [runs, setRuns] = useState<AnalysisRun[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadRuns() {
      try {
        const data = await api.getRuns();
        setRuns(data);
      } catch (err) {
        console.error('Failed to load runs', err);
      } finally {
        setLoading(false);
      }
    }
    loadRuns();
  }, []);

  return (
    <div className="max-w-6xl mx-auto px-4 py-8 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2 text-xs font-mono text-cyber-cyan">
            <History className="w-4 h-4" />
            <span>ARCHIVAL REPOSITORY</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-white mt-1">Previous Verification Runs</h1>
          <p className="text-xs text-gray-400 mt-1">
            Browse reproducible audit trials, previous agent debates, and verified solutions.
          </p>
        </div>

        <button
          onClick={onNewAnalysis}
          className="px-4 py-2 rounded-lg bg-gradient-to-r from-cyber-violet to-cyber-cyan text-white text-xs font-semibold self-start sm:self-auto hover:opacity-90 transition-opacity"
        >
          New Analysis
        </button>
      </div>

      {/* Runs Table/List */}
      <div className="glass-panel rounded-xl overflow-hidden">
        {runs.length === 0 ? (
          <div className="text-center py-16 text-gray-500 text-xs">
            No previous analysis runs found. Start your first verification above.
          </div>
        ) : (
          <div className="divide-y divide-white/5">
            {runs.map((r) => (
              <div
                key={r.id}
                role="button"
                tabIndex={0}
                onClick={() => onOpenRun(r)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    onOpenRun(r);
                  }
                }}
                className="p-4 sm:p-5 hover:bg-space-850/60 cursor-pointer transition-colors flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div className="space-y-1">
                  <div className="flex items-center space-x-2">
                    <span className="text-sm font-bold text-white">{r.problem_title}</span>
                    <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-space-850 text-cyber-violet border border-cyber-violet/30">
                      {r.domain}
                    </span>
                  </div>
                  <p className="text-xs text-gray-400 line-clamp-1 max-w-xl">{r.problem_description}</p>
                  <div className="flex items-center space-x-3 text-[10px] font-mono text-gray-500 pt-1">
                    <span className="flex items-center space-x-1">
                      <Calendar className="w-3 h-3" />
                      <span>{new Date(r.created_at).toLocaleDateString()}</span>
                    </span>
                    <span>• {r.proposals?.length || 0} proposals</span>
                    <span>• {r.challenges?.length || 0} challenges</span>
                  </div>
                </div>

                <div className="flex items-center space-x-3 self-end sm:self-auto">
                  <div className="text-right">
                    <span className={`text-[10px] font-mono px-2 py-0.5 rounded font-bold block ${
                      r.winner_status === 'VERIFIED WINNER'
                        ? 'bg-cyber-gold/20 text-cyber-gold border border-cyber-gold/40'
                        : 'bg-space-800 text-gray-300'
                    }`}>
                      {r.winner_status}
                    </span>
                    <span className="text-[10px] font-mono text-gray-500">
                      Winner: {r.winner_agent_id || 'None'}
                    </span>
                  </div>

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
