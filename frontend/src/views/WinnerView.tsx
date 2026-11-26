import React, { useState } from 'react';
import { AnalysisRun, Proposal } from '../types';
import { api } from '../services/api';
import { Trophy, ShieldCheck, CheckCircle2, AlertTriangle, Code2, ArrowRight, UserCheck } from 'lucide-react';
import { AGENT_CONFIGS } from '../constants';
import confetti from 'canvas-confetti';

interface WinnerViewProps {
  run: AnalysisRun;
  onRefreshRun: (updatedRun: AnalysisRun) => void;
}

export const WinnerView: React.FC<WinnerViewProps> = ({ run, onRefreshRun }) => {
  const winner = run.proposals?.find((p) => p.is_winner);
  const verified = run.winner_status === 'VERIFIED WINNER';
  const proposals = run.proposals || [];
  const topRanked = [...proposals].sort(
    (a, b) => b.final_evidence_score - a.final_evidence_score
  )[0];
  const challenges = run.challenges || [];
  const unresolvedChallenges = challenges.filter((c) => c.status === 'UNRESOLVED');
  const unresolvedCritical = unresolvedChallenges.filter((c) => c.severity === 'CRITICAL').length;
  const winnerChallenges = winner
    ? challenges.filter((c) => c.target_proposal_id === winner.id)
    : [];
  const disprovedCount = winnerChallenges.filter((c) => c.status === 'DISPROVED').length;
  const [showOverrideModal, setShowOverrideModal] = useState(false);
  const [overrideTargetId, setOverrideTargetId] = useState<string>('ARCHITECT');
  const [overrideReason, setOverrideReason] = useState<string>('Enterprise architecture modularity preferred for current operational scale.');
  const [submittingOverride, setSubmittingOverride] = useState(false);

  const triggerConfetti = () => {
    confetti({
      particleCount: 80,
      spread: 70,
      origin: { y: 0.6 },
      colors: ['#eab308', '#8b5cf6', '#06b6d4', '#10b981']
    });
  };

  const handleApplyOverride = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmittingOverride(true);
    try {
      const updated = await api.overrideWinner(run.id, {
        new_winner_id: overrideTargetId,
        override_reason: overrideReason
      });
      onRefreshRun(updated);
      setShowOverrideModal(false);
      triggerConfetti();
    } catch (err: any) {
      alert('Override failed: ' + (err.message || err));
    } finally {
      setSubmittingOverride(false);
    }
  };

  const config = winner ? (AGENT_CONFIGS[winner.agent_id] || AGENT_CONFIGS.VALIDATOR) : AGENT_CONFIGS.VALIDATOR;

  return (
    <div className="max-w-5xl mx-auto px-4 py-8 space-y-8">
      {/* Cinematic Reveal Banner — honest in both outcomes */}
      <div
        className={`relative rounded-2xl p-8 sm:p-12 text-center space-y-4 overflow-hidden border ${
          verified
            ? 'glass-panel-gold border-cyber-gold/50 shadow-glow-gold'
            : 'glass-panel border-amber-400/40'
        }`}
      >
        <div
          className={`inline-flex items-center space-x-2 px-3 py-1 rounded-full border text-xs font-mono ${
            verified
              ? 'bg-cyber-gold/20 border-cyber-gold/40 text-cyber-gold'
              : 'bg-amber-400/10 border-amber-400/40 text-amber-400'
          }`}
        >
          {verified ? (
            <>
              <Trophy className="w-4 h-4 fill-current animate-bounce" />
              <span>VERIFICATION COMPLETE — ALL EVIDENCE GATES PASSED</span>
            </>
          ) : (
            <>
              <AlertTriangle className="w-4 h-4" />
              <span>VERIFICATION INCONCLUSIVE — EVIDENCE GATES UNMET</span>
            </>
          )}
        </div>

        <h1 className="text-3xl sm:text-5xl font-black text-white tracking-tight uppercase">
          {winner ? winner.agent_name : 'No Verified Winner'}
        </h1>

        <p className="max-w-2xl mx-auto text-sm sm:text-base text-gray-300 font-light">
          {run.winner_reason ||
            (verified
              ? 'Verified through executed sandbox evidence and adversarial challenges.'
              : 'The run completed, but no proposal satisfied every hard evidence gate. Confidence never substitutes for evidence.')}
        </p>

        {/* Verification Status Pill */}
        <div className="pt-2">
          <span
            className={`px-4 py-1.5 rounded-full bg-space-950/80 border text-xs font-mono font-bold ${
              verified ? 'border-cyber-gold text-cyber-gold' : 'border-amber-400 text-amber-400'
            }`}
          >
            {run.winner_status}
          </span>
        </div>

        {/* Top-ranked but unverified — explicitly labelled as such */}
        {!verified && topRanked && (
          <div className="max-w-xl mx-auto mt-2 p-3 rounded-lg bg-space-950/70 border border-white/10 text-left">
            <span className="text-[10px] font-mono text-amber-400 uppercase tracking-wider">
              Top-ranked (UNVERIFIED — not a winner)
            </span>
            <p className="text-sm text-white font-semibold mt-1">
              {topRanked.agent_name} · {topRanked.final_evidence_score}/100
            </p>
            <p className="text-[11px] text-gray-400 mt-1">
              Ranked first by evidence score, but failed at least one hard gate
              (see reason above). Reporting it as the winner would fabricate a
              verification that never happened.
            </p>
          </div>
        )}
      </div>

      {/* Winning Metrics Breakdown */}
      {winner && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div className="glass-panel p-4 rounded-xl text-center">
            <span className="text-[10px] font-mono text-gray-400 uppercase">Evidence Score</span>
            <p className="text-3xl font-mono font-black text-cyber-gold mt-1">
              {winner.final_evidence_score}
              <span className="text-xs text-gray-500 font-normal">/100</span>
            </p>
          </div>
          <div className="glass-panel p-4 rounded-xl text-center">
            <span className="text-[10px] font-mono text-gray-400 uppercase">Test Pass Rate</span>
            <p className="text-3xl font-mono font-black text-emerald-400 mt-1">
              {winner.test_pass_rate}%
            </p>
          </div>
          <div className="glass-panel p-4 rounded-xl text-center">
            <span className="text-[10px] font-mono text-gray-400 uppercase">Execution Latency</span>
            <p className="text-3xl font-mono font-black text-white mt-1">
              {winner.execution_time_ms}
              <span className="text-xs text-gray-500 font-normal">ms</span>
            </p>
          </div>
          <div className="glass-panel p-4 rounded-xl text-center">
            <span className="text-[10px] font-mono text-gray-400 uppercase">Unresolved CRITICAL</span>
            <p className={`text-3xl font-mono font-black mt-1 ${unresolvedCritical === 0 ? 'text-emerald-400' : 'text-red-400'}`}>
              {unresolvedCritical}
            </p>
          </div>
        </div>
      )}

      {/* Winning Architecture Code & Details */}
      {winner && (
        <div className="glass-panel rounded-xl p-6 space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-white/10 gap-3">
            <div>
              <span className="text-xs font-mono text-cyber-gold uppercase font-bold tracking-wider">
                Winning Blueprint & Architecture
              </span>
              <h2 className="text-lg font-bold text-white mt-1">{winner.title}</h2>
            </div>

            <button
              onClick={() => setShowOverrideModal(true)}
              className="flex items-center space-x-2 px-3 py-1.5 rounded-lg bg-space-850 hover:bg-space-800 text-xs font-mono text-gray-300 border border-white/10 transition-colors"
            >
              <UserCheck className="w-3.5 h-3.5" />
              <span>Human Supervisor Override</span>
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="space-y-4">
              <div>
                <h4 className="text-xs font-mono text-gray-400 uppercase tracking-wider mb-1">
                  Why this solution won
                </h4>
                <p className="text-xs text-gray-300 leading-relaxed bg-space-900/60 p-3 rounded-lg border border-white/5">
                  {winner.approach}
                </p>
              </div>

              <div>
                <h4 className="text-xs font-mono text-gray-400 uppercase tracking-wider mb-1">
                  Verification Guarantees (from executed evidence)
                </h4>
                <ul className="space-y-1.5">
                  <li className="text-xs text-emerald-400 flex items-center space-x-2">
                    <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                    <span>
                      {winner.test_pass_rate}% of demanded tests PASSED in the isolated subprocess sandbox
                    </span>
                  </li>
                  <li className="text-xs text-emerald-400 flex items-center space-x-2">
                    <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                    <span>
                      {disprovedCount} challenge(s) disproved by demanded-test outcomes
                      {winnerChallenges.length - disprovedCount > 0
                        ? `, ${winnerChallenges.length - disprovedCount} resolved otherwise`
                        : ''}
                    </span>
                  </li>
                  <li className="text-xs text-emerald-400 flex items-center space-x-2">
                    <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                    <span>
                      Score {winner.final_evidence_score}/100 under configured weights (35/20/15/15/10/5) with challenge penalties applied
                    </span>
                  </li>
                  <li className="text-xs text-emerald-400 flex items-center space-x-2">
                    <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                    <span>
                      Hard gates passed: every planned test executed, zero FAILED, zero ERROR, zero unresolved CRITICAL against it
                    </span>
                  </li>
                </ul>
              </div>
            </div>

            <div>
              <h4 className="text-xs font-mono text-gray-400 uppercase tracking-wider mb-1">
                Verified Executable Code
              </h4>
              <pre className="p-4 rounded-lg bg-space-950 border border-white/10 text-xs font-mono text-cyber-cyan overflow-x-auto max-h-[300px] leading-relaxed whitespace-pre-wrap">
                {winner.code_implementation ||
                  '(spec-only submission — no executable code was fabricated for this proposal)'}
              </pre>
            </div>
          </div>
        </div>
      )}

      {/* No verified winner: still allow the human supervisor to decide */}
      {!winner && (
        <div className="glass-panel rounded-xl p-6 flex flex-col sm:flex-row items-center justify-between gap-4 border border-amber-400/30">
          <div>
            <h3 className="text-sm font-bold text-white">
              Human supervisor decision available
            </h3>
            <p className="text-xs text-gray-400 mt-1 max-w-xl">
              The platform will not invent a winner from unverified evidence.
              As the operator you may designate a candidate — the decision
              trail permanently records the intervention and the reason.
            </p>
          </div>
          <button
            onClick={() => setShowOverrideModal(true)}
            className="flex items-center space-x-2 px-4 py-2.5 rounded-lg bg-space-850 hover:bg-space-800 text-xs font-mono text-gray-300 border border-white/10 transition-colors shrink-0"
          >
            <UserCheck className="w-3.5 h-3.5" />
            <span>Human Supervisor Override</span>
          </button>
        </div>
      )}

      {/* Human Override Modal */}
      {showOverrideModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
          <div className="glass-panel p-6 rounded-xl max-w-lg w-full space-y-4 border border-white/20">
            <h3 className="text-base font-bold text-white flex items-center space-x-2">
              <UserCheck className="w-4 h-4 text-cyber-cyan" />
              <span>Supervisor Override Console</span>
            </h3>
            <p className="text-xs text-gray-300">
              As the human operator, you can designate an alternate winner. The decision trail will permanently record this intervention.
            </p>

            <form onSubmit={handleApplyOverride} className="space-y-4">
              <div>
                <label className="block text-xs font-mono text-gray-400 mb-1">Select Candidate</label>
                <select
                  value={overrideTargetId}
                  onChange={(e) => setOverrideTargetId(e.target.value)}
                  className="w-full bg-space-900 border border-white/10 rounded-lg px-3 py-2 text-xs text-white"
                >
                  {run.proposals?.map((p) => (
                    <option key={p.id} value={p.agent_id}>
                      {p.agent_name} ({p.title}) — Score: {p.final_evidence_score}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-mono text-gray-400 mb-1">Mandatory Justification Reason</label>
                <textarea
                  required
                  rows={3}
                  value={overrideReason}
                  onChange={(e) => setOverrideReason(e.target.value)}
                  className="w-full bg-space-900 border border-white/10 rounded-lg px-3 py-2 text-xs text-white"
                  placeholder="Explain why human supervisor is intervening..."
                />
              </div>

              <div className="flex items-center justify-end space-x-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowOverrideModal(false)}
                  className="px-3 py-1.5 rounded-lg bg-space-850 hover:bg-space-800 text-xs text-gray-400"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submittingOverride}
                  className="px-4 py-1.5 rounded-lg bg-gradient-to-r from-cyber-violet to-cyber-cyan text-white text-xs font-semibold"
                >
                  {submittingOverride ? 'Recording Override...' : 'Confirm Override'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
