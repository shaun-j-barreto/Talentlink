export type Recency =
  | { type: 'today' }
  | { type: 'hours'; value: number }
  | { type: 'days'; value: number }
  | { type: 'custom'; from: string; to: string }

export type JdMode = 'none' | 'lazy' | 'eager'

export interface SearchFilters {
  title_include: string[]
  title_exclude: string[]
  companies_include: string[]
  companies_exclude: string[]
  skills_any: string[]
  skills_all: string[]
  min_score: number
  include_unknown_dates: boolean
}

export interface SearchParams {
  keywords: string[]
  location: string | null
  locations: string[]
  recency: Recency
  platforms: string[]
  experience_min: number | null
  experience_max: number | null
  remote: boolean | null
  filters: SearchFilters
  jd: JdMode
  max_per_platform: number
}

export type SearchStatus =
  | 'queued'
  | 'running'
  | 'partial'
  | 'done'
  | 'failed'
  | 'cancelled'

export type PlatformRunStatus =
  | 'pending'
  | 'running'
  | 'ok'
  | 'error'
  | 'needs_login'
  | 'skipped'
  | 'cancelled'

export interface PlatformRun {
  id: number
  platform: string
  status: PlatformRunStatus
  jobs_found: number
  jobs_matched: number
  pages_fetched: number
  diagnostics: Record<string, unknown> | null
  error: string | null
  error_class: string | null
  started_at: string | null
  finished_at: string | null
}

export interface SearchOut {
  id: string
  params: SearchParams
  status: SearchStatus
  created_at: string
  started_at: string | null
  finished_at: string | null
  error: string | null
  result_count: number
  new_count: number
  platforms: PlatformRun[]
}

export interface SearchCreated {
  search_id: string
  status: SearchStatus
}

export interface MatchedOn {
  keywords?: string[]
  skills?: string[]
  title?: string[]
  location?: string | null
  fresh?: boolean
  reasons?: string[]
  recency?: string
}

export type JobStatus = 'new' | 'saved' | 'applied' | 'hidden' | 'rejected'
export type LivenessStatus = 'open' | 'closed' | 'unknown'
export type RiskLevel = 'none' | 'low' | 'medium' | 'high'
export type CompanyConfidence = 'unknown' | 'low' | 'medium' | 'high'
export type PostedConfidence = 'exact' | 'relative' | 'unknown'
export type ApplyType = 'easy' | 'external' | 'unknown'
export type JdStatus = 'missing' | 'pending' | 'ok' | 'error'

export interface JobSourceInfo {
  platform: string
  source_url: string | null
  canonical_url: string
}

export interface CompanyInfo {
  id: number
  name: string
  name_norm: string
  domain: string | null
  website_url: string | null
  careers_url: string | null
  linkedin_url: string | null
  ats_provider: string | null
  employee_count: number | null
  founded_year: number | null
  funding_stage: string | null
  total_raised_usd: number | null
  hq_location: string | null
  cin: string | null
  gstin: string | null
  ambitionbox_rating: number | null
  ambitionbox_reviews: number | null
  glassdoor_rating: number | null
  glassdoor_reviews: number | null
  confidence: CompanyConfidence
  risk_score: number | null
  signals: {
    score?: number
    reasons?: string[]
    signals?: Record<string, unknown>
  }
  user_verdict: 'none' | 'verified' | 'blocked'
  notes: string | null
  last_checked_at: string | null
  job_count: number
}

export interface JobSummary {
  id: number
  platform: string
  title: string
  company: string | null
  location: string | null
  salary: string | null
  employment_type: string | null
  experience_text: string | null
  experience_min: number | null
  experience_max: number | null
  experience_source: 'structured' | 'jd' | null
  salary_min_lpa: number | null
  salary_max_lpa: number | null
  salary_source: 'structured' | 'jd' | null
  remote: number | null
  posted_at: string | null
  posted_text: string | null
  posted_confidence: PostedConfidence
  canonical_url: string
  apply_type: ApplyType | null
  jd_status: JdStatus
  liveness_status: LivenessStatus
  risk_level: RiskLevel | null
  risk_flags: string[]
  source_platforms: string[]
  company_id: number | null
  company_confidence: CompanyConfidence | null
  first_seen_at: string
  match_score: number | null
  matched_on: MatchedOn | null
  is_new: boolean
  status: JobStatus
}

export interface JobDetail extends JobSummary {
  source_url: string | null
  external_id: string | null
  description: string | null
  description_html: string | null
  notes: string | null
  last_seen_at: string
  application_id: number | null
  sources: JobSourceInfo[]
}

export type ApplicationStage =
  | 'applied'
  | 'screening'
  | 'interview'
  | 'offer'
  | 'rejected'
  | 'withdrawn'

export interface ApplicationInput {
  title: string
  company: string | null
  platform: string
  job_url: string | null
  location: string | null
  salary: string | null
  work_mode: WorkMode | null
  employment_type: EmploymentType | null
  experience_text: string | null
  jd_text: string | null
  applied_at: string
  stage: ApplicationStage
  follow_up_at: string | null
  contact: string | null
  notes: string | null
}

export interface Application extends ApplicationInput {
  id: number
  source_job_id: number | null
  created_at: string
  updated_at: string
}

export interface ApplicationsPage {
  items: Application[]
  total: number
  limit: number
  offset: number
}

export interface ApplicationSummary {
  total: number
  active: number
  by_stage: Partial<Record<ApplicationStage, number>>
  follow_ups_due: number
}

export type ApplicationSort = 'newest' | 'oldest' | 'company' | 'follow_up'

export interface ApplicationFilters {
  q?: string
  stage?: ApplicationStage | null
  platform?: string | null
  applied_from?: string | null
  applied_to?: string | null
  follow_up_due?: boolean | null
  sort?: ApplicationSort
  limit?: number
  offset?: number
}

export interface JobsPage {
  items: JobSummary[]
  total: number
  limit: number
  offset: number
}

export interface PlatformInfo {
  id: string
  label: string
  short: string
  requires_login: boolean
  server_side_recency: boolean
  max_keywords: number
  implemented: boolean
  dev_only: boolean
  note: string
}

export interface SessionInfo {
  platform: string
  label: string
  status: 'saved' | 'missing'
  requires_login: boolean
  storage: string | null
  login_state: 'idle' | 'running' | 'saved' | 'failed'
  login_message: string | null
  access: 'required' | 'optional' | 'none'
  implemented: boolean
  saved_at: string | null
  expires_at: string | null
  expired: boolean
  logged_in: boolean
}

export interface SessionImportResult {
  session: SessionInfo
  imported: number
}

export interface ScoringWeights {
  title: number
  skills: number
  location: number
  recency: number
}

export interface DefaultsSettings {
  keywords: string[]
  location: string
  recency: Recency
  platforms: string[]
  max_per_platform: number
  jd_mode: JdMode
}

export interface FilterDefaults {
  title_include: string[]
  title_exclude: string[]
  companies_include: string[]
  companies_exclude: string[]
  skills_any: string[]
  skills_all: string[]
  min_score: number
  include_unknown_dates: boolean
}

export interface AppSettings {
  defaults: DefaultsSettings
  filters: FilterDefaults
  scoring: ScoringWeights
}

export interface JobStateOut {
  job_id: number
  status: JobStatus
  notes: string | null
  applied_at: string | null
  updated_at: string
}

export type SortOrder = 'newest' | 'relevance' | 'company'

export type WorkMode = 'remote' | 'hybrid' | 'onsite' | 'unknown'
export type EmploymentType =
  | 'full-time'
  | 'contract'
  | 'internship'
  | 'part-time'
  | 'unknown'

export interface JobQuery {
  sort?: SortOrder
  platform?: string | null
  platforms?: string[] | null
  status?: JobStatus | null
  statuses?: JobStatus[] | null
  min_score?: number | null
  company?: string | null
  company_exclude?: string[] | null
  company_match?: 'contains' | 'exact'
  location?: string | null
  q?: string | null
  experience_min?: number | null
  experience_max?: number | null
  salary_min?: number | null
  salary_max?: number | null
  include_unknown?: boolean
  include_unknown_experience?: boolean
  include_unknown_salary?: boolean
  include_unknown_dates?: boolean
  include_unknown_location?: boolean
  work_mode?: WorkMode | null
  work_modes?: WorkMode[] | null
  employment_type?: EmploymentType | null
  employment_types?: EmploymentType[] | null
  has_jd?: boolean | null
  jd_status?: JdStatus[] | null
  apply_type?: ApplyType[] | null
  posted_confidence?: PostedConfidence[] | null
  liveness?: LivenessStatus[] | null
  risk_level?: RiskLevel[] | null
  company_confidence?: CompanyConfidence[] | null
  hide_agencies?: boolean
  new_only?: boolean
  posted_within_hours?: number | null
  posted_from?: string | null
  posted_to?: string | null
  seen_within_days?: number | null
  limit?: number
  offset?: number
}

export type SearchEvent =
  | { type: 'snapshot'; search: SearchOut }
  | { type: 'run.started'; search_id: string; platforms: string[] }
  | { type: 'platform.started'; platform: string }
  | {
      type: 'platform.progress'
      platform: string
      pages: number
      jobs_found: number
    }
  | {
      type: 'platform.done'
      platform: string
      status: PlatformRunStatus
      jobs_found: number
      jobs_matched: number
      error: string | null
    }
  | {
      type: 'run.done'
      search_id: string
      status: SearchStatus
      error: string | null
      counts: Record<string, number>
      search?: SearchOut
    }
