import http, { request } from './request'

// ── auth ──
export const authApi = {
  login: (username: string, password: string) =>
    http.post<any>('/auth/login', { username, password }),
}

// ── scenarios ──
export const scenarioApi = {
  list: () => http.get<any>('/tensor/scenarios'),
  get: (key: string) => http.get<any>(`/tensor/scenarios/${key}`),
}

// ── executions ──
export const executionApi = {
  list: (params?: any) => http.get<any>('/tensor/executions', params),
  get: (id: number) => http.get<any>(`/tensor/executions/${id}`),
  trigger: (body: { scenario_key: string; stage: string; max_wall_seconds: number }) =>
    http.post<any>('/tensor/executions', body),
  cancel: (id: number, reason?: string) =>
    http.post<any>(`/tensor/executions/${id}/cancel`, { reason }),
}

// ── runs (TensorPhysics registry) ──
export const runApi = {
  list: (params?: any) => http.get<any>('/tensorphysics/runs', params),
  get: (runId: string, organizationId?: number) =>
    http.get<any>(`/tensorphysics/runs/${runId}`, { organization_id: organizationId }),
  artifactUrl: (runId: string, index: number) => `/tensorphysics/runs/${runId}/artifacts/${index}`,
}

// ── approvals ──
export const approvalApi = {
  list: (params?: any) => http.get<any>('/tensor/approvals', params),
  decide: (id: number, decision: 'approved' | 'rejected', note?: string) =>
    http.post<any>(`/tensor/approvals/${id}/decide`, { decision, note }),
}

// ── sessions ──
export const sessionApi = {
  list: (params?: any) => http.get<any>('/tensor/sessions', params),
  get: (id: number, afterSeq = 0) =>
    http.get<any>(`/tensor/sessions/${id}`, { after_seq: afterSeq }),
}

// ── system ──
export const systemApi = {
  health: () => http.get<any>('/tensor/system/health'),
}

// ── activity (overview board) ──
export const activityApi = {
  overview: (eventsLimit = 60) => http.get<any>('/tensor/activity', { events_limit: eventsLimit }),
}

// ── workspace (six-repo Tensor family snapshot) ──
export const workspaceApi = {
  latest: () => http.get<any>('/tensor/workspace'),
}

// ── LLM analysis (self-deployed DeepSeek via internal relay) ──
export const llmApi = {
  status: () => http.get<any>('/tensor/llm/status'),
  analyzeExecution: (id: number) => http.post<any>(`/tensor/llm/analyze/execution/${id}`, {}),
}

// ── dev missions (autonomous agent development tasks) ──
// Public execution history deliberately excludes worker credentials.
export interface MissionAttempt {
  attempt_id: string
  attempt_number: number
  status: string
  worker_id: string | null
  runner: string | null
  model: string | null
  observed_at: string
  claimed_at: string | null
  started_at: string | null
  heartbeat_at: string | null
  finished_at: string | null
  end_reason: string | null
  fail_stage: string | null
  source: 'claim' | 'reclaim' | 'ownership_change' | 'legacy_observed'
  session_id: number | null
  agent_session_id: string | null
  mission_budget_used: Record<string, unknown>
}

export interface MissionAttemptsPage {
  contract_version: 1
  mission_id: number
  mission_status: string
  history_scope: 'observed_claims_only'
  attempts: MissionAttempt[]
  has_more: boolean
  next_before_attempt: number | null
}

export const missionApi = {
  list: (params?: any) => http.get<any>('/tensor/missions', params),
  get: (id: number) => http.get<any>(`/tensor/missions/${id}`),
  attempts: (id: number, params?: { limit?: number; before_attempt?: number }) =>
    http.get<MissionAttemptsPage>(`/tensor/missions/${id}/attempts`, params),
  create: (body: {
    goal: string
    repo: string
    base_ref?: string
    co_repos?: string[]
    agent_session_id?: string
    runner?: string
    budget?: Record<string, number>
    model?: string
    acceptance_criteria?: Array<{
      statement?: string
      metric?: string
      target?: string | number
      tolerance?: string | number
      required?: boolean
      requires_code?: boolean
      requires_test?: boolean
    }>
  }) => http.post<any>('/tensor/missions', body),
  children: (id: number) => http.get<any>(`/tensor/missions/${id}/children`),
  stop: (id: number, reason?: string) =>
    http.post<any>(`/tensor/missions/${id}/stop`, { reason }),
}

// ── progress reports (published per completed mission/stage) ──
export const reportApi = {
  list: (params?: any) => http.get<any>("/tensor/reports", params),
  get: (id: number) => http.get<any>(`/tensor/reports/${id}`),
}

export const factoryApi = {
  harnessIncidents: () => http.get<any>('/tensor/factory/campaigns/harness-incidents'),
  campaignFeedback: (id: number, content: string, kind = 'business-fact') => http.post<any>(`/tensor/factory/campaigns/${id}/feedback`, { content, kind }),
  campaigns: () => http.get<any>('/tensor/factory/campaigns'),
  configureCampaign: (id: number, body: any) => request.patch<any>(`/tensor/factory/campaigns/${id}`, body),
  communityTopics: () => http.get<any>('/tensor/factory/agents/community/topics'),
  createCommunityTopic: (body: any) => http.post<any>('/tensor/factory/agents/community/topics', body),
  discussion: (after = 0) => http.get<any>(`/tensor/factory/agents/discussion/messages?after=${after}&limit=50`),
  discuss: (body: any) => http.post<any>('/tensor/factory/agents/discussion/messages', body),
  agents: () => http.get<any>('/tensor/factory/agents'),
  comparisons: () => http.get<any>('/tensor/factory/agents/comparisons'),
  configureAgent: (sid: string, body: any) => request.patch<any>(`/tensor/factory/agents/${sid}`, body),
  config: () => http.get<any>('/tensor/factory'),
  overview: () => http.get<any>('/tensor/factory/overview'),
  model: () => http.get<any>('/tensor/factory/model'),
  testModel: (): Promise<any> => request.post('/tensor/factory/model/test', {}, { timeout: 100000 }),
  draftTask: (goal: string): Promise<any> => request.post('/tensor/factory/model/draft', { goal }, { timeout: 100000 }),
}
