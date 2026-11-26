import React, { useState } from 'react';
import { api, RunEvent } from '../services/api';
import { AnalysisRun } from '../types';
import { 
  PlusCircle, Sparkles, AlertTriangle, ShieldCheck, 
  Settings2, HelpCircle, ArrowRight, Loader2, Play 
} from 'lucide-react';

interface WorkspaceViewProps {
  onRunCreated: (run: AnalysisRun) => void;
}

const STAGE_LABELS: Record<string, string> = {
  diverge: 'Diverge: generating 5 isolated proposals...',
  challenge: 'Challenge: filing evidence-backed challenges...',
  verify: 'Verify: executing tests in the isolated sandbox...',
  test: 'Sandbox: running test...',
  challenge_resolution: 'Resolving challenge from demanded-test outcome...',
  converge: 'Converge: scoring evidence and deciding gates...',
  progress: 'Pipeline working...',
};

function stageMessage(ev: RunEvent): string | null {
  if (ev.type === 'complete') {
    return ev.winner_status
      ? `Complete: ${ev.winner_status}`
      : 'Pipeline complete.';
  }
  if (ev.stage && STAGE_LABELS[ev.stage]) {
    if (ev.stage === 'test' && ev.message) return ev.message;
    if (ev.stage === 'challenge_resolution' && ev.message) return ev.message;
    return STAGE_LABELS[ev.stage];
  }
  if (ev.type === 'decision_event' && ev.summary) return ev.summary;
  return ev.message || null;
}

export const WorkspaceView: React.FC<WorkspaceViewProps> = ({ onRunCreated }) => {
  const [title, setTitle] = useState('Production LRU Cache Implementation');
  const [description, setDescription] = useState(
    'Implement a thread-safe, high-performance Least Recently Used (LRU) Cache supporting get(key) and put(key, value) in strictly O(1) average time complexity with fixed capacity constraints.'
  );
  const [domain, setDomain] = useState('Software Engineering');
  const [language, setLanguage] = useState('python');
  const [constraints, setConstraints] = useState([
    'Strict O(1) average time complexity for both get and put operations',
    'Capacity must be an integer >= 1',
    'Eviction of the oldest unaccessed entry must happen automatically when capacity is exceeded'
  ]);
  const [newConstraint, setNewConstraint] = useState('');
  const [blindMode, setBlindMode] = useState(false);
  const [redTeamEnabled, setRedTeamEnabled] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [liveLog, setLiveLog] = useState<string[]>([]);

  const handleAddConstraint = () => {
    if (newConstraint.trim()) {
      setConstraints([...constraints, newConstraint.trim()]);
      setNewConstraint('');
    }
  };

  const handleRemoveConstraint = (idx: number) => {
    setConstraints(constraints.filter((_, i) => i !== idx));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setLiveLog([]);
    setStatusMessage('Submitting problem to the verification engine...');

    try {
      const run = await api.createRun({
        problem_title: title,
        problem_description: description,
        domain,
        language,
        constraints,
        blind_mode: blindMode,
        red_team_enabled: redTeamEnabled
      });

      setStatusMessage('Run accepted — streaming live pipeline events...');
      // Real progress: WebSocket events with a polling fallback, until the
      // backend reports a terminal state. No fabricated stage timers.
      const finalRun = await api.waitForRun(run.id, (ev) => {
        const msg = stageMessage(ev);
        if (msg) {
          setStatusMessage(msg);
          setLiveLog((prev) => [...prev.slice(-14), msg]);
        }
      });

      setStatusMessage(
        finalRun.winner_status === 'VERIFIED WINNER'
          ? `Verified winner: ${finalRun.winner_agent_id} — opening reveal...`
          : `${finalRun.winner_status} — opening evidence report...`
      );
      setTimeout(() => onRunCreated(finalRun), 500);
    } catch (err: any) {
      alert('Failed to execute analysis: ' + (err.message || err));
      setSubmitting(false);
      setStatusMessage(null);
    }
  };

  const loadPreset = (type: 'lru' | 'twosum' | 'concurrency') => {
    if (type === 'lru') {
      setTitle('Production LRU Cache Implementation');
      setDescription('Implement a high-performance Least Recently Used (LRU) Cache supporting get(key) and put(key, value) in O(1) time complexity with capacity limit.');
      setDomain('Software Engineering');
      setConstraints([
        'Strict O(1) time complexity for get and put',
        'Capacity >= 1',
        'Automatic eviction of oldest unaccessed entry'
      ]);
    } else if (type === 'concurrency') {
      setTitle('Design an API that handles concurrent requests while preventing duplicate transactions');
      setDescription('Design an API that handles concurrent requests while preventing duplicate transactions. Multiple threads may submit the same transaction id at the same time; exactly one submission may be accepted and the rest must be rejected as duplicates.');
      setDomain('Software Engineering');
      setConstraints([
        'Exactly one acceptance per transaction id',
        'Thread safe',
        'Reject duplicates'
      ]);
    } else {
      setTitle('Two Sum Optimal Lookup');
      setDescription('Given an array of integers nums and an integer target, return indices of the two numbers such that they add up to target in O(N) time.');
      setDomain('Software Engineering');
      setConstraints([
        'Exactly one valid answer exists',
        'Same element cannot be used twice',
        'Target can be negative, zero, or positive'
      ]);
    }
  };

  return (
    <div className="max-w-4xl mx-auto px-4 py-8 space-y-6">
      {/* Header */}
      <div>
        <div className="flex items-center space-x-2 text-xs font-mono text-cyber-violet">
          <PlusCircle className="w-4 h-4" />
          <span>NEW VERIFICATION RUN</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-white mt-1">Problem Submission Workspace</h1>
        <p className="text-xs text-gray-400 mt-1">
          Define the objective, specify boundaries, and initiate autonomous multi-agent verification.
        </p>
      </div>

      {/* Preset pills */}
      <div className="flex items-center space-x-2 text-xs font-mono">
        <span className="text-gray-500">Quick Presets:</span>
        <button
          type="button"
          onClick={() => loadPreset('lru')}
          className="px-2.5 py-1 rounded bg-space-850 hover:bg-space-800 text-cyber-cyan border border-cyber-cyan/30 transition-colors"
        >
          LRU Cache (O(1) Memory Engine)
        </button>
        <button
          type="button"
          onClick={() => loadPreset('twosum')}
          className="px-2.5 py-1 rounded bg-space-850 hover:bg-space-800 text-cyber-violet border border-cyber-violet/30 transition-colors"
        >
          Two Sum (Optimal Lookup)
        </button>
        <button
          type="button"
          onClick={() => loadPreset('concurrency')}
          className="px-2.5 py-1 rounded bg-space-850 hover:bg-space-800 text-cyber-magenta border border-cyber-magenta/30 transition-colors"
        >
          Concurrent Duplicate Transactions (Race)
        </button>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6">
        {/* Core details */}
        <div className="glass-panel p-6 rounded-xl space-y-4">
          <div>
            <label className="block text-xs font-mono text-gray-300 uppercase tracking-wider mb-1">
              Problem Title
            </label>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full bg-space-900 border border-white/10 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-cyber-cyan font-medium"
              placeholder="e.g. Distributed Consensus Engine"
            />
          </div>

          <div>
            <label className="block text-xs font-mono text-gray-300 uppercase tracking-wider mb-1">
              Problem Specification & Requirements
            </label>
            <textarea
              required
              rows={4}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full bg-space-900 border border-white/10 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-cyber-cyan font-mono"
              placeholder="Describe the operational expectations, contracts, and inputs/outputs..."
            />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-mono text-gray-300 uppercase tracking-wider mb-1">
                Domain
              </label>
              <select
                value={domain}
                onChange={(e) => setDomain(e.target.value)}
                className="w-full bg-space-900 border border-white/10 rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-cyber-cyan"
              >
                <option value="Software Engineering">Software Engineering</option>
                <option value="Data Science & ML">Data Science & ML</option>
                <option value="Strategic Planning">Strategic Planning</option>
                <option value="Research & Analysis">Research & Analysis</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-mono text-gray-300 uppercase tracking-wider mb-1">
                Execution Language / Runtime
              </label>
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="w-full bg-space-900 border border-white/10 rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-cyber-cyan"
              >
                <option value="python">Python 3.12 (Subprocess Sandbox)</option>
                <option value="typescript">TypeScript / Node.js</option>
              </select>
            </div>
          </div>
        </div>

        {/* Explicit Constraints Extraction */}
        <div className="glass-panel p-6 rounded-xl space-y-4">
          <label className="block text-xs font-mono text-gray-300 uppercase tracking-wider">
            Explicit Operational Constraints & Boundaries
          </label>
          <div className="space-y-2">
            {constraints.map((c, i) => (
              <div key={i} className="flex items-center justify-between p-2 rounded bg-space-850 border border-white/5 text-xs text-gray-200 font-mono">
                <span>• {c}</span>
                <button
                  type="button"
                  onClick={() => handleRemoveConstraint(i)}
                  className="text-gray-500 hover:text-red-400 text-xs px-2"
                >
                  ✕
                </button>
              </div>
            ))}
          </div>

          <div className="flex items-center space-x-2">
            <input
              type="text"
              value={newConstraint}
              onChange={(e) => setNewConstraint(e.target.value)}
              placeholder="Add another explicit constraint..."
              className="flex-1 bg-space-900 border border-white/10 rounded-lg px-3 py-1.5 text-xs text-white focus:outline-none focus:border-cyber-cyan"
            />
            <button
              type="button"
              onClick={handleAddConstraint}
              className="px-3 py-1.5 rounded-lg bg-space-800 hover:bg-space-700 text-xs text-white border border-white/10 font-medium"
            >
              Add
            </button>
          </div>
        </div>

        {/* Verification Flags */}
        <div className="glass-panel p-6 rounded-xl grid grid-cols-1 md:grid-cols-2 gap-4">
          <label className="flex items-start space-x-3 cursor-pointer">
            <input
              type="checkbox"
              checked={blindMode}
              onChange={(e) => setBlindMode(e.target.checked)}
              className="mt-1 rounded bg-space-900 border-white/20 text-cyber-violet focus:ring-0"
            />
            <div>
              <span className="text-xs font-semibold text-white">Blind Evaluation Mode</span>
              <p className="text-[11px] text-gray-400">Mask agent names during scoring to prevent persona or model name bias.</p>
            </div>
          </label>

          <label className="flex items-start space-x-3 cursor-pointer">
            <input
              type="checkbox"
              checked={redTeamEnabled}
              onChange={(e) => setRedTeamEnabled(e.target.checked)}
              className="mt-1 rounded bg-space-900 border-white/20 text-cyber-magenta focus:ring-0"
            />
            <div>
              <span className="text-xs font-semibold text-white">Red Team Adversarial Audit</span>
              <p className="text-[11px] text-gray-400">Deploy dedicated adversarial subagent to attempt to disprove the leading proposal.</p>
            </div>
          </label>
        </div>

        {/* Submit */}
        {submitting && liveLog.length > 0 && (
          <div className="glass-panel p-4 rounded-xl space-y-1.5">
            <span className="text-[10px] font-mono text-cyber-cyan uppercase tracking-wider">
              Live pipeline stream (WebSocket)
            </span>
            <div className="space-y-1 max-h-40 overflow-y-auto">
              {liveLog.map((line, i) => (
                <div
                  key={`${i}-${line.slice(0, 24)}`}
                  className="text-[11px] font-mono text-gray-400 flex items-start space-x-2"
                >
                  <span className="text-cyber-violet shrink-0">›</span>
                  <span className="truncate">{line}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
          {statusMessage && (
            <div className="flex items-center space-x-2 text-xs font-mono text-cyber-cyan">
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>{statusMessage}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full sm:w-auto ml-auto flex items-center justify-center space-x-2 px-6 py-3 rounded-xl bg-gradient-to-r from-cyber-violet to-cyber-cyan text-white font-semibold text-sm hover:opacity-90 shadow-glow-violet transition-all disabled:opacity-50 active:scale-95"
          >
            {submitting ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Running Pipeline...</span>
              </>
            ) : (
              <>
                <Play className="w-4 h-4 fill-current" />
                <span>Dispatch to Multi-Agent Engine</span>
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  );
};
