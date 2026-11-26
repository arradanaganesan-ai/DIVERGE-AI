import React from 'react';
import { AnalysisRun } from '../types';
import { FileText, Download, Clock, ShieldCheck, CheckCircle2, AlertTriangle, ArrowRight } from 'lucide-react';

interface DecisionViewProps {
  run: AnalysisRun;
}

export const DecisionView: React.FC<DecisionViewProps> = ({ run }) => {
  const events = run.decision_events || [];

  const handleDownloadJSON = () => {
    const dataStr = 'data:text/json;charset=utf-8,' + encodeURIComponent(JSON.stringify(run, null, 2));
    const downloadAnchor = document.createElement('a');
    downloadAnchor.setAttribute('href', dataStr);
    downloadAnchor.setAttribute('download', `diverge-audit-${run.id}.json`);
    document.body.appendChild(downloadAnchor);
    downloadAnchor.click();
    downloadAnchor.remove();
  };

  const handleDownloadReport = () => {
    let reportText = `DIVERGE AI — VERIFICATION AUDIT REPORT\n`;
    reportText += `=========================================\n`;
    reportText += `Problem: ${run.problem_title}\n`;
    reportText += `Domain: ${run.domain}\n`;
    reportText += `Date: ${new Date(run.created_at).toLocaleString()}\n`;
    reportText += `Winner: ${run.winner_agent_id || 'None'} (${run.winner_status})\n`;
    reportText += `Winner Justification: ${run.winner_reason || 'N/A'}\n\n`;
    reportText += `PROPOSALS EVALUATED (${run.proposals?.length || 0}):\n`;
    run.proposals?.forEach((p, idx) => {
      reportText += `\n[${idx + 1}] ${p.agent_name} - ${p.title}\n`;
      reportText += `    Evidence Score: ${p.final_evidence_score}/100\n`;
      reportText += `    Test Pass Rate: ${p.test_pass_rate}%\n`;
      reportText += `    Execution Time: ${p.execution_time_ms} ms\n`;
      reportText += `    Approach: ${p.approach}\n`;
    });
    reportText += `\nCHRONOLOGICAL AUDIT TRAIL:\n`;
    run.decision_events?.forEach((e, idx) => {
      reportText += `[${new Date(e.timestamp).toLocaleTimeString()}] [${e.phase}] ${e.summary}\n`;
    });

    const blob = new Blob([reportText], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `diverge-verification-report-${run.id}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="max-w-4xl mx-auto px-4 py-8 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2 text-xs font-mono text-cyber-cyan">
            <FileText className="w-4 h-4" />
            <span>IMMUTABLE AUDIT RECORD</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-white mt-1">Decision Trail & Audit</h1>
          <p className="text-xs text-gray-400 mt-1">
            Timestamped trace of every state transition, agent challenge, and evidence computation.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <button
            onClick={handleDownloadReport}
            className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-space-850 hover:bg-space-800 text-xs font-mono text-gray-200 border border-white/10 transition-colors"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Export Report (TXT)</span>
          </button>
          <button
            onClick={handleDownloadJSON}
            className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-space-850 hover:bg-space-800 text-xs font-mono text-cyber-cyan border border-cyber-cyan/30 transition-colors"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Audit JSON</span>
          </button>
        </div>
      </div>

      {/* Timeline */}
      <div className="glass-panel p-6 rounded-xl space-y-6">
        <h3 className="text-xs font-mono text-gray-300 uppercase tracking-wider flex items-center space-x-2">
          <Clock className="w-4 h-4 text-cyber-violet" />
          <span>Chronological Decision Events ({events.length} Events)</span>
        </h3>

        <div className="relative border-l border-white/10 ml-3 pl-6 space-y-6">
          {events.map((evt, idx) => (
            <div key={evt.id || idx} className="relative group">
              {/* Dot */}
              <div className="absolute -left-[31px] top-1 w-2.5 h-2.5 rounded-full bg-cyber-cyan border-2 border-space-950 group-hover:scale-125 transition-transform" />

              <div className="space-y-1">
                <div className="flex items-center space-x-2">
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-space-850 text-cyber-violet border border-cyber-violet/30">
                    {evt.phase}
                  </span>
                  <span className="text-[10px] font-mono text-gray-500">
                    {new Date(evt.timestamp).toLocaleTimeString()}
                  </span>
                </div>

                <p className="text-xs text-white font-medium">{evt.summary}</p>

                {evt.evidence_payload && Object.keys(evt.evidence_payload).length > 0 && (
                  <pre className="text-[10px] font-mono text-gray-400 bg-space-950 p-2 rounded border border-white/5 overflow-x-auto max-w-xl">
                    {JSON.stringify(evt.evidence_payload, null, 2)}
                  </pre>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
