import React, { useState, useEffect } from 'react';
import { Navbar } from './components/Navbar';
import { LandingView } from './views/LandingView';
import { DashboardView } from './views/DashboardView';
import { WorkspaceView } from './views/WorkspaceView';
import { ArenaView } from './views/ArenaView';
import { ChallengeView } from './views/ChallengeView';
import { VerificationView } from './views/VerificationView';
import { ExecutionMonitorView } from './views/ExecutionMonitorView';
import { ComparisonView } from './views/ComparisonView';
import { WinnerView } from './views/WinnerView';
import { DecisionView } from './views/DecisionView';
import { HistoryView } from './views/HistoryView';
import { PersonasView } from './views/PersonasView';
import { SettingsView } from './views/SettingsView';
import { AnalysisRun } from './types';
import { api } from './services/api';

export function App() {
  const [currentView, setCurrentView] = useState<string>('landing');
  const [activeRun, setActiveRun] = useState<AnalysisRun | null>(null);

  // Load latest run on mount if available
  useEffect(() => {
    async function loadLatest() {
      try {
        const runs = await api.getRuns();
        if (runs && runs.length > 0) {
          setActiveRun(runs[0]);
        }
      } catch (e) {
        console.error('Failed to load initial run', e);
      }
    }
    loadLatest();
  }, []);

  const handleRunCreated = (run: AnalysisRun) => {
    setActiveRun(run);
    setCurrentView('winner');
  };

  const handleOpenRun = (run: AnalysisRun) => {
    setActiveRun(run);
    setCurrentView('winner');
  };

  const renderView = () => {
    switch (currentView) {
      case 'landing':
        return (
          <LandingView
            onStart={() => setCurrentView('dashboard')}
            onExplore={() => setCurrentView('arena')}
          />
        );
      case 'dashboard':
        return (
          <DashboardView
            onNewAnalysis={() => setCurrentView('workspace')}
            onOpenRun={handleOpenRun}
          />
        );
      case 'workspace':
        return <WorkspaceView onRunCreated={handleRunCreated} />;
      case 'arena':
        return activeRun ? <ArenaView run={activeRun} /> : <DashboardView onNewAnalysis={() => setCurrentView('workspace')} onOpenRun={handleOpenRun} />;
      case 'challenge':
        return activeRun ? <ChallengeView run={activeRun} /> : <DashboardView onNewAnalysis={() => setCurrentView('workspace')} onOpenRun={handleOpenRun} />;
      case 'verification':
        return activeRun ? <VerificationView run={activeRun} /> : <DashboardView onNewAnalysis={() => setCurrentView('workspace')} onOpenRun={handleOpenRun} />;
      case 'execution':
        return activeRun ? <ExecutionMonitorView run={activeRun} onRefreshRun={setActiveRun} /> : <DashboardView onNewAnalysis={() => setCurrentView('workspace')} onOpenRun={handleOpenRun} />;
      case 'comparison':
        return activeRun ? <ComparisonView run={activeRun} /> : <DashboardView onNewAnalysis={() => setCurrentView('workspace')} onOpenRun={handleOpenRun} />;
      case 'winner':
        return activeRun ? <WinnerView run={activeRun} onRefreshRun={(updated) => setActiveRun(updated)} /> : <DashboardView onNewAnalysis={() => setCurrentView('workspace')} onOpenRun={handleOpenRun} />;
      case 'decision':
        return activeRun ? <DecisionView run={activeRun} /> : <DashboardView onNewAnalysis={() => setCurrentView('workspace')} onOpenRun={handleOpenRun} />;
      case 'history':
        return <HistoryView onOpenRun={handleOpenRun} onNewAnalysis={() => setCurrentView('workspace')} />;
      case 'agents':
        return <PersonasView />;
      case 'settings':
        return <SettingsView />;
      default:
        return <LandingView onStart={() => setCurrentView('dashboard')} onExplore={() => setCurrentView('arena')} />;
    }
  };

  return (
    <div className="min-h-screen bg-space-950 text-gray-100 flex flex-col font-sans selection:bg-cyber-violet selection:text-white">
      <Navbar
        currentView={currentView}
        onNavigate={(view) => setCurrentView(view)}
        activeRunTitle={activeRun?.problem_title}
        hasActiveRun={!!activeRun}
      />
      <main className="flex-1 pb-16">{renderView()}</main>

      {/* Global Footer */}
      <footer className="border-t border-white/5 py-6 px-4 text-center text-xs font-mono text-gray-500">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-2">
          <span>DIVERGE AI — Next-Generation Multi-Agent Verification Platform</span>
          <span className="text-gray-400">DIVERGE. CHALLENGE. CONVERGE.</span>
        </div>
      </footer>
    </div>
  );
}

export default App;
