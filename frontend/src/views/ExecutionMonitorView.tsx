import React, { useEffect, useMemo, useState } from 'react';
import { api, RunEvent } from '../services/api';
import { AnalysisRun } from '../types';
import {
  Activity, Radio, CheckCircle2, XCircle, AlertTriangle,
  RotateCcw, Loader2, ShieldCheck,
} from 'lucide-react';
import { AGENT_CONFIGS } from '../constants';

interface ExecutionMonitorViewProps {
  run: AnalysisRun;
  onRefreshRun?: (updated: AnalysisRun) => void;
}

const PHASES = ['PENDING', 'DIVERGING', 'CHALLENGING', 'VERIFYING', 'CONVERGED'];

const STATUS_STYLES: Record<string, string> = {
  PASSED: 'text-emerald-400 border-emerald-400/30 bg-emerald-400/10',
  FAILED: 'text-red-400 border-red-400/30 bg-red-400/10',
  ERROR: 'text-orange-400 border-orange-400/30 bg-orange-400/10',
  'NOT TESTED': 'text-gray-400 border-white/10 bg-white/5',
};

export const ExecutionMonitorView: React.FC<ExecutionMonitorViewProps> = ({
  run,
  onRefreshRun,
}) => {
  const [live, setLive] = useState<RunEvent[]>([]);
  const [current, setCurrent] = useState<AnalysisRun>(run);
  const [replayInfo, setReplayInfo] = useState<any>(null);
  const [replaying, setReplaying] = useState(false);

  // Follow the run: WebSocket events + polling fallback until terminal.
  useEffect(() => {
    let mounted = true;
    api
      .waitForRun(run.id, (ev) => {
        if (mounted) setLive((prev) => [...prev.slice(-300), ev]);
      })
      .then((final) => {
        if (mounted) {
          setCurrent(final);
          onRefreshRun?.(final);
        }
      })
      .catch(() => {
        /* run may be gone; rendered state remains */
      });
    return () => {
      mounted = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run.id]);

  const phaseIndex = Math.max(0, PHASES.indexOf(current.status));
  const terminal = current.status === 'CONVERGED' || current.status === 'FAILED';

  // Prefer the live stream; fall back to the persisted decision trail so
  // the monitor still shows history when WebSocket is unavailable.
  const logLines = useMemo(() => {
    if (live.length > 0) {
      return live.map((ev, i) => ({
        key: `live-${i}`,
        text:
          ev.type === 'decision_event'
            ? `[${ev.event_type}] ${ev.summary}`
            : ev.type === 'complete'
            ? `Pipeline ${ev.status}${ev.winner_status ? ` — ${ev.winner_status}` : ''}`
            : ev.message || ev.summary || ev.type,
        tone:
          ev.type === 'complete'
            ? 'text-cyber-gold'
            : ev.type === 'decision_event'
            ? 'text-cyber-cyan'
            : 'text-gray-400',
      }));
    }
    return (current.decision_events || []).map((e) => ({
      key: e.id,
      text: `[${e.event_type}] ${e.summary}`,
      tone: 'text-gray-400',
    }));
  }, [live, current.decision_events]);

  const handleReplay = async () => {
    setReplaying(true);
    try {
      const rp = await api.replayRun(run.id);
      setReplayInfo(rp);
    } catch (err: any) {
      alert('Replay failed: ' + (err.message || err));
    } finally {
      setReplaying(false);
    }
  };

  return (
    <div className="max-w-6xl mx-auto px-4 py-8 space-y-6">
      {/* Header + phase progress */}
      <div className="glass-panel p-6 rounded-xl space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div>
            <div className="flex items-center space-x-2 text-xs font-mono text-cyber-cyan">
              <Radio className="w-4 h-4 animate-pulse" />
              <span>LIVE EXECUTION MONITOR</span>
            </div>
            <h1 className="text-xl font-extrabold text-white mt-1">
              {current.problem_title}
            </h1>
            <p className="text-xs text-gray-400 mt-0.5 font-mono">
              run {current.id.slice(0, 8)} · {current.status}
              {current.winner_status ? ` · ${current.winner_status}` : ''}
            </p>
          </div>
          <button
            onClick={handleReplay}
            disabled={replaying}
            className="flex items-center space-x-2 px-3 py-2 rounded-lg bg-space-850 hover:bg-space-800 text-xs font-mono text-gray-300 border border-white/10 transition-colors disabled:opacity-50"
          >
            {replaying ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <RotateCcw className="w-3.5 h-3.5" />
            )}
            <span>Replay Decision Trail</span>
          </button>
        </div>

        {/* Phase rail */}
        <div className="flex items-center space-x-1">
          {PHASES.map((phase, i) => (
            <div key={phase} className="flex-1">
              <div
                className={`h-1.5 rounded-full transition-all ${
                  i < phaseIndex || (terminal && i <= phaseIndex)
                    ? 'bg-gradient-to-r from-cyber-violet to-cyber-cyan'
                    : i === phaseIndex
                    ? 'bg-cyber-cyan animate-pulse'
                    : 'bg-white/10'
                }`}
              />
              <span
                className={`block text-[9px] font-mono mt-1 tracking-wider ${
                  i <= phaseIndex ? 'text-cyber-cyan' : 'text-gray-600'
                }`}
              >
                {phase}
              </span>
            </div>
          ))}
        </div>

        {current.status === 'FAILED' && (
          <div className="text-xs font-mono text-red-400 flex items-center space-x-2">
            <XCircle className="w-4 h-4" />
            <span>
              Pipeline FAILED — see the decision trail for the recorded cause.
            </span>
          </div>
        )}
      </div>

      {replayInfo && (
        <div className="glass-panel p-4 rounded-xl text-xs font-mono space-y-1">
          <span className="text-cyber-violet uppercase tracking-wider text-[10px]">
            Replay verification
          </span>
          <div className="text-gray-300">
            {replayInfo.replayed_count} decision event(s) replayed in order.
          </div>
          <div
            className={
              replayInfo.fingerprint?.matches
                ? 'text-emerald-400'
                : 'text-amber-400'
            }
          >
            Fingerprint {replayInfo.fingerprint?.matches
              ? 'MATCHES — run is reproducible'
              : 'does not match (run state changed since recording)'}
            {' · '}
            stored {String(replayInfo.fingerprint?.stored || '').slice(0, 12)}…
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Live log */}
        <div className="lg:col-span-2 glass-panel p-5 rounded-xl space-y-3">
          <div className="flex items-center space-x-2 pb-2 border-b border-white/10">
            <Activity className="w-4 h-4 text-cyber-cyan" />
            <span className="text-xs font-mono text-gray-300 uppercase tracking-wider">
              Pipeline event stream
            </span>
            {!terminal && (
              <span className="text-[10px] font-mono text-cyber-violet animate-pulse ml-auto">
                LIVE
              </span>
            )}
          </div>
          <div className="space-y-1 max-h-[420px] overflow-y-auto pr-1">
            {logLines.length === 0 && (
              <p className="text-xs text-gray-500 font-mono">
                Waiting for events…
              </p>
            )}
            {logLines.map((line) => (
              <div
                key={line.key}
                className={`text-[11px] font-mono leading-relaxed ${line.tone}`}
              >
                <span className="text-gray-600">›</span> {line.text}
              </div>
            ))}
          </div>
        </div>

        {/* Per-proposal execution tally */}
        <div className="glass-panel p-5 rounded-xl space-y-3">
          <span className="text-xs font-mono text-gray-300 uppercase tracking-wider">
            Proposal execution status
          </span>
          <div className="space-y-2">
            {(current.proposals || []).map((p) => {
              const cfg = AGENT_CONFIGS[p.agent_id];
              return (
                <div
                  key={p.id}
                  className="p-2.5 rounded-lg bg-space-900/70 border border-white/5 space-y-1"
                >
                  <div className="flex items-center justify-between">
                    <span
                      className="text-xs font-bold"
                      style={{ color: cfg?.color || '#06b6d4' }}
                    >
                      {p.agent_id}
                    </span>
                    <span
                      className={`text-[10px] font-mono px-1.5 py-0.5 rounded border ${
                        p.test_pass_rate === 100
                          ? STATUS_STYLES.PASSED
                          : p.test_pass_rate > 0
                          ? STATUS_STYLES.ERROR
                          : STATUS_STYLES['NOT TESTED']
                      }`}
                    >
                      {p.test_pass_rate}% pass
                    </span>
                  </div>
                  <div className="flex items-center justify-between text-[10px] font-mono text-gray-500">
                    <span>score {p.final_evidence_score}</span>
                    <span>{Math.round(p.execution_time_ms)} ms</span>
                  </div>
                  {p.is_winner && (
                    <div className="flex items-center space-x-1 text-[10px] font-mono text-cyber-gold">
                      <ShieldCheck className="w-3 h-3" />
                      <span>VERIFIED WINNER</span>
                    </div>
                  )}
                  {p.autopsy_report && (
                    <div className="flex items-center space-x-1 text-[10px] font-mono text-amber-400">
                      <AlertTriangle className="w-3 h-3" />
                      <span>failure autopsy recorded</span>
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {/* Test status legend / tally */}
          <div className="pt-2 border-t border-white/10 space-y-1">
            {(current.test_cases || []).length > 0 && (
              <div className="text-[10px] font-mono text-gray-500">
                {current.test_cases.length} test case(s) registered ·{' '}
                {current.challenges?.length || 0} challenge(s) filed
              </div>
            )}
            <div className="flex flex-wrap gap-1.5 pt-1">
              {['PASSED', 'FAILED', 'ERROR', 'NOT TESTED'].map((s) => (
                <span
                  key={s}
                  className={`text-[9px] font-mono px-1.5 py-0.5 rounded border ${STATUS_STYLES[s]}`}
                >
                  {s}
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
