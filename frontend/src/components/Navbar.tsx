import React from 'react';
import { 
  Compass, LayoutDashboard, PlusCircle, ShieldAlert, Cpu, 
  FlaskConical, Activity, GitCompare, Trophy, FileText, 
  History, Users, Settings 
} from 'lucide-react';

interface NavbarProps {
  currentView: string;
  onNavigate: (view: string) => void;
  activeRunTitle?: string;
  hasActiveRun: boolean;
}

export const Navbar: React.FC<NavbarProps> = ({ currentView, onNavigate, activeRunTitle, hasActiveRun }) => {
  const navItems = [
    { id: 'landing', label: 'Overview', icon: Compass },
    { id: 'dashboard', label: 'Command Centre', icon: LayoutDashboard },
    { id: 'workspace', label: 'New Problem', icon: PlusCircle },
    { id: 'arena', label: 'Agent Arena', icon: Users, disabled: !hasActiveRun },
    { id: 'challenge', label: 'Debate Room', icon: ShieldAlert, disabled: !hasActiveRun },
    { id: 'verification', label: 'Verification Lab', icon: FlaskConical, disabled: !hasActiveRun },
    { id: 'execution', label: 'Live Monitor', icon: Activity, disabled: !hasActiveRun },
    { id: 'comparison', label: 'Comparison Studio', icon: GitCompare, disabled: !hasActiveRun },
    { id: 'winner', label: 'Winner Reveal', icon: Trophy, disabled: !hasActiveRun },
    { id: 'decision', label: 'Decision Trail', icon: FileText, disabled: !hasActiveRun },
    { id: 'history', label: 'Run History', icon: History },
    { id: 'agents', label: 'Personas', icon: Cpu },
    { id: 'settings', label: 'Settings', icon: Settings },
  ];

  return (
    <header className="sticky top-0 z-50 glass-panel border-b border-white/10 px-4 py-2.5 backdrop-blur-xl">
      <div className="max-w-7xl mx-auto flex items-center justify-between">
        {/* Brand logo & tagline */}
        <div 
          className="flex items-center space-x-3 cursor-pointer group"
          onClick={() => onNavigate('landing')}
        >
          <div className="w-9 h-9 rounded-lg bg-gradient-to-tr from-cyber-violet via-cyber-cyan to-cyber-magenta flex items-center justify-center p-[2px] shadow-glow-violet group-hover:scale-105 transition-transform">
            <div className="w-full h-full bg-space-950 rounded-[6px] flex items-center justify-center">
              <span className="font-mono font-black text-sm text-transparent bg-clip-text bg-gradient-to-r from-cyber-cyan to-cyber-violet">D//</span>
            </div>
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <span className="font-black tracking-wider text-base text-white">DIVERGE</span>
              <span className="text-[10px] font-mono tracking-widest px-1.5 py-0.5 rounded bg-cyber-violet/20 text-cyber-violet border border-cyber-violet/40">AI LAB</span>
            </div>
            <p className="text-[10px] font-mono text-gray-400 tracking-wider">DIVERGE. CHALLENGE. CONVERGE.</p>
          </div>
        </div>

        {/* Active Problem Pill if loaded */}
        {hasActiveRun && (
          <div 
            onClick={() => onNavigate('winner')}
            className="hidden md:flex items-center space-x-2 px-3 py-1 rounded-full bg-space-900 border border-cyber-cyan/30 text-xs font-mono text-gray-300 cursor-pointer hover:border-cyber-cyan transition-colors"
          >
            <span className="w-2 h-2 rounded-full bg-cyber-cyan animate-ping"></span>
            <span className="text-gray-400">ACTIVE:</span>
            <span className="text-white max-w-[180px] truncate">{activeRunTitle || 'Active Analysis'}</span>
          </div>
        )}

        {/* Action button */}
        <div className="flex items-center space-x-2">
          <button
            onClick={() => onNavigate('workspace')}
            className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-gradient-to-r from-cyber-violet to-cyber-cyan text-white text-xs font-semibold hover:opacity-90 shadow-glow-violet transition-all active:scale-95"
          >
            <PlusCircle className="w-3.5 h-3.5" />
            <span>New Analysis</span>
          </button>
        </div>
      </div>

      {/* Persistent Navigation Bar */}
      <nav className="max-w-7xl mx-auto mt-2 overflow-x-auto py-1 scrollbar-none flex items-center space-x-1 border-t border-white/5">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = currentView === item.id;
          return (
            <button
              key={item.id}
              disabled={item.disabled}
              onClick={() => onNavigate(item.id)}
              className={`flex items-center space-x-1.5 px-2.5 py-1 rounded-md text-xs font-medium whitespace-nowrap transition-all ${
                item.disabled
                  ? 'opacity-30 cursor-not-allowed text-gray-600'
                  : isActive
                  ? 'bg-cyber-violet/20 text-cyber-cyan border border-cyber-violet/40 shadow-glow-cyan'
                  : 'text-gray-400 hover:text-gray-200 hover:bg-space-850'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>
    </header>
  );
};
