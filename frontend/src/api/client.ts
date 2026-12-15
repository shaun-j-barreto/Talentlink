import type {
  AppSettings,
  Application,
  ApplicationFilters,
  ApplicationInput,
  ApplicationSummary,
  ApplicationsPage,
  JobDetail,
  JobQuery,
  JobStateOut,
  JobsPage,
  PlatformInfo,
  SearchCreated,
  SearchEvent,
  SearchOut,
  SearchParams,
  SessionImportResult,
  SessionInfo,
} from './types'

const BASE = '/api'

export class ApiError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

function errorMessage(payload: unknown, fallback: string): string {
  if (!payload || typeof payload !== 'object') return fallback
  const detail = (payload as { detail?: unknown }).detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (item && typeof item === 'object') {
          const record = item as { msg?: string; loc?: unknown[] }
          const where = Array.isArray(record.loc) ? record.loc.join('.') : ''
          return [where, record.msg].filter(Boolean).join(': ')
        }
        return String(item)
      })
      .filter(Boolean)
      .join('; ')
  }
  return fallback
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    headers: {
      Accept: 'application/json',
      ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
      ...init?.headers,
    },
    ...init,
  })
  if (!response.ok) {
    let payload: unknown
    try {
      payload = await response.json()
    } catch {
      payload = null
    }
    throw new ApiError(
      errorMessage(payload, `Request failed (${response.status})`),
      response.status,
    )
  }
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

function queryString(params: Record<string, unknown>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '') continue
    search.set(key, String(value))
  }
  const serialized = search.toString()
  return serialized ? `?${serialized}` : ''
}

function jobQuery(query: JobQuery): string {
  return queryString({
    sort: query.sort,
    platform: query.platform,
    status: query.status,
    min_score: query.min_score,
    company: query.company,
    location: query.location,
    q: query.q,
    experience_min: query.experience_min,
    experience_max: query.experience_max,
    salary_min: query.salary_min,
    salary_max: query.salary_max,
    include_unknown: query.include_unknown,
    work_mode: query.work_mode,
    employment_type: query.employment_type,
    has_jd: query.has_jd,
    new_only: query.new_only,
    posted_within_hours: query.posted_within_hours,
    posted_from: query.posted_from,
    posted_to: query.posted_to,
    limit: query.limit,
    offset: query.offset,
  })
}

function applicationQuery(query: ApplicationFilters): string {
  return queryString({
    q: query.q,
    stage: query.stage,
    platform: query.platform,
    applied_from: query.applied_from,
    applied_to: query.applied_to,
    follow_up_due: query.follow_up_due,
    sort: query.sort,
    limit: query.limit,
    offset: query.offset,
  })
}

export const api = {
  health: () =>
    request<{ status: string; version: string; timezone: string }>('/health'),

  platforms: () => request<PlatformInfo[]>('/platforms'),

  sessions: () => request<SessionInfo[]>('/sessions'),

  startLogin: (platform: string, force = false) =>
    request<{ status: string; message?: string }>(
      `/sessions/${platform}/login${force ? '?force=true' : ''}`,
      { method: 'POST' },
    ),

  saveSession: (platform: string) =>
    request<{ status: string; message?: string }>(
      `/sessions/${platform}/save`,
      { method: 'POST' },
    ),

  importSession: (platform: string, raw: string, browser = 'Brave') =>
    request<SessionImportResult>(`/sessions/${platform}/import`, {
      method: 'POST',
      body: JSON.stringify({ raw, browser }),
    }),

  clearSession: (platform: string) =>
    request<void>(`/sessions/${platform}`, { method: 'DELETE' }),

  getSettings: () => request<AppSettings>('/settings'),

  saveSettings: (settings: AppSettings) =>
    request<AppSettings>('/settings', {
      method: 'PUT',
      body: JSON.stringify(settings),
    }),

  resetSettings: () =>
    request<AppSettings>('/settings/reset', { method: 'POST' }),

  listSearches: (limit = 20) =>
    request<SearchOut[]>(`/searches${queryString({ limit })}`),

  getSearch: (searchId: string) =>
    request<SearchOut>(`/searches/${searchId}`),

  createSearch: (params: SearchParams) =>
    request<SearchCreated>('/searches', {
      method: 'POST',
      body: JSON.stringify(params),
    }),

  cancelSearch: (searchId: string) =>
    request<{ cancelled: boolean }>(`/searches/${searchId}/cancel`, {
      method: 'POST',
    }),

  getJobs: (searchId: string, query: JobQuery = {}) =>
    request<JobsPage>(`/searches/${searchId}/jobs${jobQuery(query)}`),

  getJob: (jobId: number, searchId?: string | null) =>
    request<JobDetail>(
      `/jobs/${jobId}${queryString({ search_id: searchId ?? undefined })}`,
    ),

  fetchJd: (jobId: number, searchId?: string | null) =>
    request<JobDetail>(
      `/jobs/${jobId}/fetch-jd${queryString({
        search_id: searchId ?? undefined,
      })}`,
      { method: 'POST' },
    ),

  patchJob: (jobId: number, patch: { status?: string; notes?: string }) =>
    request<JobStateOut>(`/jobs/${jobId}`, {
      method: 'PATCH',
      body: JSON.stringify(patch),
    }),

  listApplications: (query: ApplicationFilters = {}) =>
    request<ApplicationsPage>(`/applications${applicationQuery(query)}`),

  applicationSummary: () =>
    request<ApplicationSummary>('/applications/summary'),

  createApplication: (payload: ApplicationInput) =>
    request<Application>('/applications', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateApplication: (id: number, payload: Partial<ApplicationInput>) =>
    request<Application>(`/applications/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteApplication: (id: number) =>
    request<void>(`/applications/${id}`, { method: 'DELETE' }),

  applicationsExportUrl: (query: ApplicationFilters = {}) =>
    `/api/export/applications${applicationQuery(query)}`,

  exportUrl: (searchId: string, extra: Record<string, string> = {}) =>
    `${BASE}/export${queryString({ search_id: searchId, ...extra })}`,

  eventsUrl: (searchId: string) =>
    `${BASE}/searches/${searchId}/events`,
}

export function parseEvent(event: MessageEvent<string>): SearchEvent | null {
  try {
    return JSON.parse(event.data) as SearchEvent
  } catch {
    return null
  }
}
