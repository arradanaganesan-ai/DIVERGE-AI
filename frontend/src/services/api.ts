import { AnalysisRun, SystemStats, Agent, TestExecution } from '../types';

// Base URL is configurable per environment; defaults to the local backend.
const API_BASE: string =
  ((import.meta as any).env?.VITE_API_BASE as string | undefined) ||
  'http://localhost:8000/api';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body?.detail || JSON.stringify(body);
    } catch {
      /* non-JSON error body */
    }
    throw new Error(`${res.status} ${detail}`);
  }
  return res.json() as Promise<T>;
}

/** A live pipeline event pushed by the backend over WebSocket. */
export interface RunEvent {
  type: 'progress' | 'decision_event' | 'replay' | 'complete';
  run_id?: string;
  stage?: string;
  message?: string;
  phase?: string;
  event_type?: string;
  summary?: string;
  evidence?: Record<string, any>;
  status?: string;
  winner_status?: string;
  winner_agent?: string;
  ts?: string;
  events?: any[];
}

function wsUrl(runId: string): string {
  return `${API_BASE.replace(/^http/, 'ws')}/runs/${runId}/ws`;
}

function isTerminal(status?: string): boolean {
  return status === 'CONVERGED' || status === 'FAILED' || status === 'MISSING';
}

export const api = {
  async getHealth() {
    return request<any>('/health');
  },

  async getStats(): Promise<SystemStats> {
    return request<SystemStats>('/stats');
  },

  async getAgents(): Promise<Agent[]> {
    return request<Agent[]>('/agents');
  },

  async getRuns(): Promise<AnalysisRun[]> {
    return request<AnalysisRun[]>('/runs');
  },

  async getRun(id: string): Promise<AnalysisRun> {
    return request<AnalysisRun>(`/runs/${id}`);
  },

  async createRun(payload: {
    problem_title: string;
    problem_description: string;
    domain: string;
    desired_outcome?: string;
    constraints: string[];
    language?: string;
    expected_output?: string;
    evaluation_weights?: Record<string, number>;
    blind_mode?: boolean;
    red_team_enabled?: boolean;
  }): Promise<AnalysisRun> {
    return request<AnalysisRun>('/runs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  },

  async getExecutions(runId: string): Promise<TestExecution[]> {
    return request<TestExecution[]>(`/runs/${runId}/executions`);
  },

  async getReport(runId: string): Promise<any> {
    return request<any>(`/runs/${runId}/report`);
  },

  async getAnalysis(runId: string): Promise<any> {
    return request<any>(`/runs/${runId}/analysis`);
  },

  async replayRun(runId: string): Promise<any> {
    return request<any>(`/runs/${runId}/replay`, { method: 'POST' });
  },

  async overrideWinner(
    runId: string,
    payload: {
      rejected_winner_id?: string;
      new_winner_id: string;
      override_reason: string;
      custom_weights?: Record<string, number>;
    }
  ): Promise<AnalysisRun> {
    return request<AnalysisRun>(`/runs/${runId}/override`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  },

  async getConfig() {
    return request<any>('/settings/config');
  },

  async updateConfig(payload: any) {
    return request<any>('/settings/config', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  },

  /**
   * Follow a run until it reaches a terminal state.
   *
   * Streams live events over WebSocket when available and always keeps a
   * polling fallback (1.5s) so progress never depends on a single channel.
   * Resolves with the final, fully-populated run.
   */
  waitForRun(
    runId: string,
    onEvent?: (event: RunEvent) => void
  ): Promise<AnalysisRun> {
    return new Promise((resolve, reject) => {
      let settled = false;
      let ws: WebSocket | null = null;
      let interval = 0;

      const cleanup = () => {
        if (interval) window.clearInterval(interval);
        if (ws) {
          ws.onmessage = null;
          ws.onerror = null;
          ws.onclose = null;
          try {
            ws.close();
          } catch {
            /* already closed */
          }
        }
      };
      const finish = (run: AnalysisRun) => {
        if (settled) return;
        settled = true;
        cleanup();
        resolve(run);
      };
      const fail = (err: Error) => {
        if (settled) return;
        settled = true;
        cleanup();
        reject(err);
      };

      const poll = async () => {
        if (settled) return;
        try {
          const run = await api.getRun(runId);
          if (isTerminal(run.status)) finish(run);
        } catch (err) {
          /* transient network error — keep polling */
        }
      };

      // Live channel (best effort). Polling below is the safety net.
      try {
        ws = new WebSocket(wsUrl(runId));
        ws.onmessage = (raw) => {
          try {
            const data = JSON.parse(raw.data) as RunEvent;
            if (data.type === 'replay' && Array.isArray(data.events)) {
              // Expand the persisted trail so consumers see the same
              // chronological events as a live run.
              for (const ev of data.events) {
                onEvent?.({ ...ev, type: 'decision_event' } as RunEvent);
              }
            } else {
              onEvent?.(data);
            }
            if (data.type === 'complete') void poll();
          } catch {
            /* malformed frame — ignore */
          }
        };
        ws.onerror = () => {
          /* WebSocket unavailable — polling continues */
        };
      } catch {
        /* no WebSocket support — polling continues */
      }

      interval = window.setInterval(poll, 1500);
      void poll();
    });
  },
};
