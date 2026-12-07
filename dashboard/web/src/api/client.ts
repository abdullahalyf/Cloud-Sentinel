import type {
  ActionsResponse,
  AgentDetailResponse,
  AlertsResponse,
  AlertsConfigView,
  AlertTestResult,
  CommandRequest,
  CommandResponse,
  ExplainReport,
  FleetResponse,
  GraphResponse,
  HealthResponse,
  IncidentPostmortem,
  JudgeProvidersView,
  HealDecisionRequest,
  HealProposalRow,
  HealProposalsResponse,
  MemoryHistoryResponse,
  MemoryImportResult,
  MemoryRow,
  MetricsResponse,
  NodeFeed,
  PolicyView,
  PutMemoryRequest,
  RoiReport,
  ToolCallDecisionRequest,
  ToolCallRow,
  ToolCallsResponse,
  SimilarIncidentsView,
  UpdateAlertsConfig,
  VerdictsResponse,
} from './types';

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(`API Error ${status}: ${detail}`);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

/**
 * Where the C2 API lives. Default '' = same origin: `/v1/...` goes through the Vite dev proxy,
 * nginx (Docker) or a Vercel rewrite. Set VITE_API_URL (e.g. https://cloudsentinel-api-s080.onrender.com)
 * at build time to call the API directly instead; the API then needs CS_CORS_ORIGINS for this site.
 */
export const BASE_URL: string = (import.meta.env.VITE_API_URL ?? '').trim().replace(/\/+$/, '');

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const url = `${BASE_URL}${path}`;
  const headers = new Headers(options.headers || {});

  if (!headers.has('Content-Type') && options.body && typeof options.body === 'string') {
    headers.set('Content-Type', 'application/json');
  }

  let res: Response;
  try {
    res = await fetch(url, { ...options, headers });
  } catch (err: unknown) {
    const message = err instanceof Error ? err.message : 'Network request failed';
    throw new ApiError(0, message);
  }

  if (!res.ok) {
    let detail = res.statusText || `Request failed with status ${res.status}`;
    try {
      const data = await res.json();
      if (data && typeof data.detail === 'string') {
        detail = data.detail;
      }
    } catch {
      // Body is not JSON, keep fallback detail
    }
    throw new ApiError(res.status, detail);
  }

  return res.json() as Promise<T>;
}

export type SimilarIncidentTarget = { agentId: string } | { incidentId: number };

export function similarIncidentsPath(target: SimilarIncidentTarget): string {
  return 'agentId' in target
    ? `/v1/agents/${encodeURIComponent(target.agentId)}/similar-incidents?k=3`
    : `/v1/incidents/${target.incidentId}/similar?k=3`;
}

export const settingsPaths = {
  judge: '/v1/judge/providers',
  alerts: '/v1/alerts/config',
  testAlert: '/v1/alerts/test',
  memoryImport: '/v1/memory/import',
} as const;

export const api = {
  getHealth: (signal?: AbortSignal) => request<HealthResponse>('/v1/health', { signal }),

  getFleet: () => request<FleetResponse>('/v1/fleet'),

  getAgent: (id: string) => request<AgentDetailResponse>(`/v1/agents/${encodeURIComponent(id)}`),

  getAgentNodes: (id: string, minutes = 10, limit = 100) =>
    request<NodeFeed>(`/v1/agents/${encodeURIComponent(id)}/nodes?minutes=${minutes}&limit=${limit}`),

  getAgentExplain: (id: string, minutes = 10) =>
    request<ExplainReport>(`/v1/agents/${encodeURIComponent(id)}/explain?minutes=${minutes}`),

  getMetrics: (minutes = 5, agentId?: string) => {
    const params = new URLSearchParams({ minutes: minutes.toString() });
    if (agentId) params.append('agent_id', agentId);
    return request<MetricsResponse>(`/v1/metrics?${params.toString()}`);
  },

  getGraph: (minutes = 2) => request<GraphResponse>(`/v1/graph?minutes=${minutes}`),

  getVerdicts: (limit = 20) => request<VerdictsResponse>(`/v1/verdicts?limit=${limit}`),

  getActions: (limit = 50) => request<ActionsResponse>(`/v1/actions?limit=${limit}`),

  getAlerts: (limit = 50) => request<AlertsResponse>(`/v1/alerts?limit=${limit}`),

  postCommand: (agentId: string, body: CommandRequest) =>
    request<CommandResponse>(`/v1/agents/${encodeURIComponent(agentId)}/commands`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  getMemory: (agentId: string) =>
    request<MemoryRow>(`/v1/agents/${encodeURIComponent(agentId)}/memory`),

  putMemory: (agentId: string, body: PutMemoryRequest) =>
    request<MemoryRow>(`/v1/agents/${encodeURIComponent(agentId)}/memory`, {
      method: 'PUT',
      body: JSON.stringify(body),
    }),

  getMemoryHistory: (agentId: string, limit = 10) =>
    request<MemoryHistoryResponse>(`/v1/agents/${encodeURIComponent(agentId)}/memory/history?limit=${limit}`),

  getToolCalls: (status?: string, limit = 50) => {
    const params = new URLSearchParams({ limit: limit.toString() });
    if (status) params.append('status', status);
    return request<ToolCallsResponse>(`/v1/tool-calls?${params.toString()}`);
  },

  getToolCall: (id: number) => request<ToolCallRow>(`/v1/tool-calls/${id}`),

  decideToolCall: (id: number, body: ToolCallDecisionRequest) =>
    request<ToolCallRow>(`/v1/tool-calls/${id}/decision`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  getHealProposals: (status?: string, agentId?: string, limit = 50) => {
    const params = new URLSearchParams({ limit: limit.toString() });
    if (status) params.append('status', status);
    if (agentId) params.append('agent_id', agentId);
    return request<HealProposalsResponse>(`/v1/heal-proposals?${params.toString()}`);
  },

  getHealProposal: (id: number) => request<HealProposalRow>(`/v1/heal-proposals/${id}`),

  decideHealProposal: (id: number, body: HealDecisionRequest) =>
    request<HealProposalRow>(`/v1/heal-proposals/${id}/decision`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  getRoi: () => request<RoiReport>('/v1/roi'),

  getPolicy: () => request<PolicyView>('/v1/policy'),

  getSimilarIncidents: (target: SimilarIncidentTarget) => request<SimilarIncidentsView>(similarIncidentsPath(target)),

  getIncidentPostmortem: (incidentId: number) =>
    request<IncidentPostmortem>(`/v1/incidents/${incidentId}/postmortem`),

  getJudgeProviders: () => request<JudgeProvidersView>(settingsPaths.judge),

  getAlertsConfig: () => request<AlertsConfigView>(settingsPaths.alerts),

  updateAlertsConfig: (changes: UpdateAlertsConfig) =>
    request<AlertsConfigView>(settingsPaths.alerts, { method: 'PUT', body: JSON.stringify(changes) }),

  testAlert: () => request<AlertTestResult>(settingsPaths.testAlert, { method: 'POST' }),

  importMemory: async (file: File): Promise<MemoryImportResult> => {
    const body = new FormData();
    body.set('file', file);
    try {
      return await request<MemoryImportResult>(settingsPaths.memoryImport, { method: 'POST', body });
    } catch (error) {
      if (import.meta.env.VITE_MOCK_MEMORY_IMPORT !== '1' || !(error instanceof ApiError) || error.status !== 404) {
        throw error;
      }
      const health = await request<HealthResponse>('/v1/health');
      if (health.mode !== 'mock') throw error;
      const { previewMemoryImport } = await import('./mockMemoryImport');
      return previewMemoryImport(file);
    }
  },

  resetMock: () => request<{ ok: boolean }>('/v1/mock/reset', { method: 'POST' }),
};
