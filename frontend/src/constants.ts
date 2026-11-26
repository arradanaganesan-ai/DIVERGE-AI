export const AGENT_CONFIGS: Record<string, {
  name: string;
  title: string;
  color: string;
  badge: string;
  desc: string;
}> = {
  ARCHITECT: {
    name: 'Nexus-Architect',
    title: 'System & Enterprise Architect',
    color: '#8b5cf6',
    badge: 'ARCH',
    desc: 'Specializes in structural clarity, sentinel wrappers, modular decoupling, and long-term maintainability.'
  },
  OPTIMIZER: {
    name: 'Aether-Optimizer',
    title: 'High-Performance Engineer',
    color: '#06b6d4',
    badge: 'OPTI',
    desc: 'Obsessed with minimum instruction counts, cache locality, C-extensions, and zero heap allocations.'
  },
  CRITIC: {
    name: 'Vigil-Critic',
    title: 'Adversarial Code & Logic Auditor',
    color: '#ec4899',
    badge: 'CRIT',
    desc: 'Unrelenting code skeptic; actively uncovers hidden quadratic scans, race conditions, and boundary violations.'
  },
  INNOVATOR: {
    name: 'Hyperion-Innovator',
    title: 'Creative & Novel Synthesizer',
    color: '#3b82f6',
    badge: 'INNO',
    desc: 'Explores non-traditional approaches, heuristic data structures, functional paradigms, and telemetry journals.'
  },
  VALIDATOR: {
    name: 'Aegis-Validator',
    title: 'Correctness & Reliability Inspector',
    color: '#10b981',
    badge: 'VALI',
    desc: 'Focuses on mathematical invariants, strict precondition assertions, and rock-solid deterministic behavior.'
  }
};
