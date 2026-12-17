import type {
  AppSettings,
  Application,
  ApplicationFilters,
  ApplicationInput,
  ApplicationSummary,
  ApplicationsPage,
  CompanyInfo,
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
    if (Array.isArray(value)) {
      for (const item of value) {
        if (item === undefined || item === null || item === '') continue
        search.append(key, String(item))
      }
      continue
    }
    search.set(key, String(value))
  }
  const serialized = search.toString()
  return serialized ? `?${serialized}` : ''
}

function jobQuery(query: JobQuery): string {
  return queryString({
    sort: query.sort,
    platform: query.platform,
    platforms: query.platforms,
    status: query.status,
    statuses: query.statuses,
    min_score: query.min_score,
    company: query.company,
    company_exclude: query.company_exclude,
    company_match: query.company_match,
    location: query.location,
    q: query.q,
    experience_min: query.experience_min,
    experience_max: query.experience_max,
    salary_min: query.salary_min,
    salary_max: query.salary_max,
    include_unknown: query.include_unknown,
    include_unknown_experience: query.include_unknown_experience,
    include_unknown_salary: query.include_unknown_salary,
    include_unknown_dates: query.include_unknown_dates,
    include_unknown_location: query.include_unknown_location,
    work_mode: query.work_mode,
    work_modes: query.work_modes,
    employment_type: query.employment_type,
    employment_types: query.employment_types,
    has_jd: query.has_jd,
    jd_status: query.jd_status,
    apply_type: query.apply_type,
    posted_confidence: query.posted_confidence,
    liveness: query.liveness,
    risk_level: query.risk_level,
    company_confidence: query.company_confidence,
    hide_agencies: query.hide_agencies,
    new_only: query.new_only,
    posted_within_hours: query.posted_within_hours,
    posted_from: query.posted_from,
    posted_to: query.posted_to,
    seen_within_days: query.seen_within_days,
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

  getCompany: (companyId: number) =>
    request<CompanyInfo>(`/companies/${companyId}`),

  refreshCompany: (companyId: number, checks: string[] = []) =>
    request<CompanyInfo>(`/companies/${companyId}/refresh`, {
      method: 'POST',
      body: JSON.stringify({ checks }),
    }),

  patchCompany: (
    companyId: number,
    patch: Partial<{
      user_verdict: 'none' | 'verified' | 'blocked'
      notes: string | null
      website_url: string | null
      careers_url: string | null
      linkedin_url: string | null
      cin: string | null
      gstin: string | null
    }>,
  ) =>
    request<CompanyInfo>(`/companies/${companyId}`, {
      method: 'PATCH',
      body: JSON.stringify(patch),
    }),

  fetchJd: (jobId: number, searchId?: string | null) =>
    request<JobDetail>(
      `/jobs/${jobId}/fetch-jd${queryString({
        search_id: searchId ?? undefined,
      })}`,
      { method: 'POST' },
    ),

  checkLiveness: (jobId: number, searchId?: string | null) =>
    request<JobDetail>(
      `/jobs/${jobId}/check-liveness${queryString({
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

  exportUrl: (
    searchId: string,
    extra: Record<string, string | string[]> = {},
  ) => `${BASE}/export${queryString({ search_id: searchId, ...extra })}`,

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
