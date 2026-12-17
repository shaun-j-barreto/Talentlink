import { Filter, RotateCcw, Search, X } from 'lucide-react'

import type {
  ApplyType,
  CompanyConfidence,
  EmploymentType,
  JobStatus,
  JdStatus,
  LivenessStatus,
  PostedConfidence,
  RiskLevel,
  SortOrder,
  WorkMode,
} from '@/api/types'
import { Input, Select } from '@/components/ui/input'
import { platformStyle } from '@/lib/platforms'
import { cn } from '@/lib/utils'

export type PostedWithin = 'any' | '24h' | '3d' | '7d' | '30d' | 'custom'

export interface ResultFilterState {
  sort: SortOrder
  platforms: string[]
  statuses: JobStatus[]
  q: string
  company: string
  companyMatch: 'contains' | 'exact'
  companyExclude: string
  location: string
  experienceMin: string
  experienceMax: string
  salaryMin: string
  salaryMax: string
  includeUnknownExperience: boolean
  includeUnknownSalary: boolean
  includeUnknownDates: boolean
  includeUnknownLocation: boolean
  workModes: WorkMode[]
  employmentTypes: EmploymentType[]
  postedWithin: PostedWithin
  postedFrom: string
  postedTo: string
  seenWithinDays: string
  minScore: number
  hasJd: boolean
  newOnly: boolean
  postedConfidences: PostedConfidence[]
  applyTypes: ApplyType[]
  jdStatuses: JdStatus[]
  livenesses: LivenessStatus[]
  riskLevels: RiskLevel[]
  companyConfidences: CompanyConfidence[]
  hideAgencies: boolean
}

export function defaultResultFilters(): ResultFilterState {
  return {
    sort: 'newest',
    platforms: [],
    statuses: [],
    q: '',
    company: '',
    companyMatch: 'contains',
    companyExclude: '',
    location: '',
    experienceMin: '',
    experienceMax: '',
    salaryMin: '',
    salaryMax: '',
    includeUnknownExperience: false,
    includeUnknownSalary: false,
    includeUnknownDates: false,
    includeUnknownLocation: false,
    workModes: [],
    employmentTypes: [],
    postedWithin: 'any',
    postedFrom: '',
    postedTo: '',
    seenWithinDays: '',
    minScore: 0,
    hasJd: false,
    newOnly: false,
    postedConfidences: [],
    applyTypes: [],
    jdStatuses: [],
    livenesses: [],
    riskLevels: [],
    companyConfidences: [],
    hideAgencies: false,
  }
}

const STATUS_OPTIONS: { value: JobStatus; label: string }[] = [
  { value: 'new', label: 'New' },
  { value: 'saved', label: 'Saved' },
  { value: 'applied', label: 'Applied' },
  { value: 'hidden', label: 'Hidden' },
  { value: 'rejected', label: 'Rejected' },
]

const SORT_OPTIONS: { value: SortOrder; label: string }[] = [
  { value: 'newest', label: 'Newest first' },
  { value: 'relevance', label: 'Best match' },
  { value: 'company', label: 'Company A–Z' },
]

const WORK_MODE_OPTIONS: { value: WorkMode; label: string }[] = [
  { value: 'remote', label: 'Remote' },
  { value: 'hybrid', label: 'Hybrid' },
  { value: 'onsite', label: 'On-site' },
  { value: 'unknown', label: 'Unknown' },
]

const EMPLOYMENT_OPTIONS: { value: EmploymentType; label: string }[] = [
  { value: 'full-time', label: 'Full-time' },
  { value: 'contract', label: 'Contract' },
  { value: 'internship', label: 'Internship' },
  { value: 'part-time', label: 'Part-time' },
  { value: 'unknown', label: 'Unknown' },
]

const POSTED_CONFIDENCE_OPTIONS: {
  value: PostedConfidence
  label: string
}[] = [
  { value: 'exact', label: 'Exact' },
  { value: 'relative', label: 'Relative' },
  { value: 'unknown', label: 'Unknown' },
]

const APPLY_TYPE_OPTIONS: { value: ApplyType; label: string }[] = [
  { value: 'easy', label: 'Easy apply' },
  { value: 'external', label: 'External' },
  { value: 'unknown', label: 'Unknown' },
]

const JD_STATUS_OPTIONS: { value: JdStatus; label: string }[] = [
  { value: 'ok', label: 'Has JD' },
  { value: 'pending', label: 'Pending' },
  { value: 'missing', label: 'Missing' },
  { value: 'error', label: 'Error' },
]

const LIVENESS_OPTIONS: { value: LivenessStatus; label: string }[] = [
  { value: 'open', label: 'Open' },
  { value: 'closed', label: 'Closed' },
  { value: 'unknown', label: 'Unknown' },
]

const RISK_OPTIONS: { value: RiskLevel; label: string }[] = [
  { value: 'none', label: 'None' },
  { value: 'low', label: 'Low' },
  { value: 'medium', label: 'Medium' },
  { value: 'high', label: 'High' },
]

const COMPANY_CONFIDENCE_OPTIONS: {
  value: CompanyConfidence
  label: string
}[] = [
  { value: 'high', label: 'High' },
  { value: 'medium', label: 'Medium' },
  { value: 'low', label: 'Low' },
  { value: 'unknown', label: 'Unknown' },
]

function ToggleChips<T extends string>({
  label,
  options,
  selected,
  onChange,
}: {
  label: string
  options: { value: T; label: string }[]
  selected: T[]
  onChange: (values: T[]) => void
}) {
  const toggle = (value: T) => {
    onChange(
      selected.includes(value)
        ? selected.filter((item) => item !== value)
        : [...selected, value],
    )
  }
  return (
    <div>
      <label className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
        {label}
      </label>
      <div className="mt-1 flex flex-wrap gap-1">
        {options.map((option) => {
          const active = selected.includes(option.value)
          return (
            <button
              key={option.value}
              type="button"
              aria-pressed={active}
              onClick={() => toggle(option.value)}
              className={cn(
                'border px-2 py-1 text-[10px] font-medium',
                active
                  ? 'border-primary bg-accent text-accent-foreground'
                  : 'border-border bg-transparent text-muted-foreground hover:border-border-strong hover:text-foreground',
              )}
            >
              {option.label}
            </button>
          )
        })}
      </div>
    </div>
  )
}

export function activeFilterCount(filters: ResultFilterState): number {
  let count = 0
  if (filters.platforms.length) count += 1
  if (filters.statuses.length) count += 1
  if (filters.q.trim()) count += 1
  if (filters.company.trim()) count += 1
  if (filters.companyExclude.trim()) count += 1
  if (filters.location.trim()) count += 1
  if (filters.experienceMin.trim() || filters.experienceMax.trim()) count += 1
  if (filters.salaryMin.trim() || filters.salaryMax.trim()) count += 1
  if (
    filters.includeUnknownExperience ||
    filters.includeUnknownSalary ||
    filters.includeUnknownDates ||
    filters.includeUnknownLocation
  )
    count += 1
  if (filters.workModes.length) count += 1
  if (filters.employmentTypes.length) count += 1
  if (filters.postedWithin !== 'any') count += 1
  if (filters.seenWithinDays.trim()) count += 1
  if (filters.minScore > 0) count += 1
  if (filters.hasJd) count += 1
  if (filters.newOnly) count += 1
  if (filters.postedConfidences.length) count += 1
  if (filters.applyTypes.length) count += 1
  if (filters.jdStatuses.length) count += 1
  if (filters.livenesses.length) count += 1
  if (filters.riskLevels.length) count += 1
  if (filters.companyConfidences.length) count += 1
  if (filters.hideAgencies) count += 1
  return count
}

export function ResultsFilters({
  total,
  filters,
  platforms,
  expanded,
  onChange,
  onClear,
}: {
  total: number
  filters: ResultFilterState
  platforms: string[]
  expanded: boolean
  onChange: (filters: ResultFilterState) => void
  onClear: () => void
}) {
  const set = <K extends keyof ResultFilterState>(
    key: K,
    value: ResultFilterState[K],
  ) => onChange({ ...filters, [key]: value })

  const active = activeFilterCount(filters)

  return (
    <div className="border-b border-border">
      <div className="flex flex-wrap items-center gap-2 px-3 py-2">
        <span className="flex items-center gap-1.5 text-[11px] font-medium text-muted-foreground">
          <Filter className="h-3 w-3" />
          <span className="tabular-nums text-foreground">{total}</span> results
        </span>

        <div className="relative ml-auto w-full sm:w-56">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3 w-3 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={filters.q}
            onChange={(event) => set('q', event.target.value)}
            placeholder="Skills / keywords…"
            className="h-8 pl-7 pr-7 text-xs"
            aria-label="Filter results"
          />
          {filters.q ? (
            <button
              type="button"
              onClick={() => set('q', '')}
              className="absolute right-1.5 top-1/2 -translate-y-1/2 p-0.5 text-muted-foreground hover:text-foreground"
              aria-label="Clear keyword filter"
            >
              <X className="h-3 w-3" />
            </button>
          ) : null}
        </div>

        <Select
          aria-label="Sort results"
          className="h-8 w-auto min-w-32 text-xs"
          value={filters.sort}
          onChange={(event) => set('sort', event.target.value as SortOrder)}
        >
          {SORT_OPTIONS.map((item) => (
            <option key={item.value} value={item.value}>
              {item.label}
            </option>
          ))}
        </Select>
      </div>

      {expanded ? (
        <div className="border-t border-border bg-muted/30 p-3">
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
            <ToggleChips
              label="Portals"
              options={platforms.map((item) => ({
                value: item,
                label: platformStyle(item).label,
              }))}
              selected={filters.platforms}
              onChange={(values) => set('platforms', values)}
            />

            <ToggleChips
              label="Status"
              options={STATUS_OPTIONS}
              selected={filters.statuses}
              onChange={(values) => set('statuses', values)}
            />

            <ToggleChips
              label="Work mode"
              options={WORK_MODE_OPTIONS}
              selected={filters.workModes}
              onChange={(values) => set('workModes', values)}
            />

            <ToggleChips
              label="Employment type"
              options={EMPLOYMENT_OPTIONS}
              selected={filters.employmentTypes}
              onChange={(values) => set('employmentTypes', values)}
            />

            <div>
              <label className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
                Experience (years)
              </label>
              <div className="mt-1 grid grid-cols-2 gap-2">
                <Input
                  aria-label="Minimum experience"
                  type="number"
                  min={0}
                  max={60}
                  className="h-8 text-xs"
                  placeholder="From"
                  value={filters.experienceMin}
                  onChange={(event) =>
                    set('experienceMin', event.target.value)
                  }
                />
                <Input
                  aria-label="Maximum experience"
                  type="number"
                  min={0}
                  max={60}
                  className="h-8 text-xs"
                  placeholder="To"
                  value={filters.experienceMax}
                  onChange={(event) =>
                    set('experienceMax', event.target.value)
                  }
                />
              </div>
            </div>

            <div>
              <label className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
                Salary (LPA)
              </label>
              <div className="mt-1 grid grid-cols-2 gap-2">
                <Input
                  aria-label="Minimum salary LPA"
                  type="number"
                  min={0}
                  step={0.5}
                  className="h-8 text-xs"
                  placeholder="From"
                  value={filters.salaryMin}
                  onChange={(event) => set('salaryMin', event.target.value)}
                />
                <Input
                  aria-label="Maximum salary LPA"
                  type="number"
                  min={0}
                  step={0.5}
                  className="h-8 text-xs"
                  placeholder="To"
                  value={filters.salaryMax}
                  onChange={(event) => set('salaryMax', event.target.value)}
                />
              </div>
            </div>

            <div>
              <label className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
                Company
              </label>
              <div className="mt-1 flex gap-1">
                <Input
                  aria-label="Filter by company"
                  className="h-8 text-xs"
                  placeholder="Company name"
                  value={filters.company}
                  onChange={(event) => set('company', event.target.value)}
                />
                <Select
                  aria-label="Company match mode"
                  className="h-8 w-24 text-xs"
                  value={filters.companyMatch}
                  onChange={(event) =>
                    set(
                      'companyMatch',
                      event.target.value as 'contains' | 'exact',
                    )
                  }
                >
                  <option value="contains">Contains</option>
                  <option value="exact">Exact</option>
                </Select>
              </div>
            </div>

            <div>
              <label className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
                Company exclude
              </label>
              <Input
                aria-label="Exclude companies"
                className="mt-1 h-8 text-xs"
                placeholder="Staffing agency"
                value={filters.companyExclude}
                onChange={(event) => set('companyExclude', event.target.value)}
              />
            </div>

            <div>
              <label className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
                Locations
              </label>
              <Input
                aria-label="Filter by location"
                className="mt-1 h-8 text-xs"
                placeholder="Bangalore, Delhi, Mumbai"
                value={filters.location}
                onChange={(event) => set('location', event.target.value)}
              />
            </div>

            <div>
              <label className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
                Posted within
              </label>
              <Select
                aria-label="Filter by posted date"
                className="mt-1 h-8 text-xs"
                value={filters.postedWithin}
                onChange={(event) =>
                  set('postedWithin', event.target.value as PostedWithin)
                }
              >
                <option value="any">Any time</option>
                <option value="24h">Last 24 hours</option>
                <option value="3d">Last 3 days</option>
                <option value="7d">Last 7 days</option>
                <option value="30d">Last 30 days</option>
                <option value="custom">Custom range</option>
              </Select>
              {filters.postedWithin === 'custom' ? (
                <div className="mt-1 grid grid-cols-2 gap-2">
                  <Input
                    aria-label="Posted from"
                    type="date"
                    className="h-8 text-xs"
                    value={filters.postedFrom}
                    onChange={(event) =>
                      set('postedFrom', event.target.value)
                    }
                  />
                  <Input
                    aria-label="Posted to"
                    type="date"
                    className="h-8 text-xs"
                    value={filters.postedTo}
                    onChange={(event) => set('postedTo', event.target.value)}
                  />
                </div>
              ) : null}
            </div>

            <div>
              <label className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
                Seen in the last (days)
              </label>
              <Input
                aria-label="Seen within days"
                type="number"
                min={1}
                max={3650}
                className="mt-1 h-8 text-xs"
                placeholder="Any time"
                value={filters.seenWithinDays}
                onChange={(event) =>
                  set('seenWithinDays', event.target.value)
                }
              />
            </div>

            <div>
              <label className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
                Minimum match score
              </label>
              <Select
                aria-label="Filter by match score"
                className="mt-1 h-8 text-xs"
                value={String(filters.minScore)}
                onChange={(event) =>
                  set('minScore', Number(event.target.value))
                }
              >
                <option value="0">Any</option>
                <option value="0.25">0.25</option>
                <option value="0.5">0.50</option>
                <option value="0.65">0.65</option>
                <option value="0.75">0.75</option>
              </Select>
            </div>

            <ToggleChips
              label="Posted date confidence"
              options={POSTED_CONFIDENCE_OPTIONS}
              selected={filters.postedConfidences}
              onChange={(values) => set('postedConfidences', values)}
            />

            <ToggleChips
              label="Apply type"
              options={APPLY_TYPE_OPTIONS}
              selected={filters.applyTypes}
              onChange={(values) => set('applyTypes', values)}
            />

            <ToggleChips
              label="Description"
              options={JD_STATUS_OPTIONS}
              selected={filters.jdStatuses}
              onChange={(values) => set('jdStatuses', values)}
            />

            <ToggleChips
              label="Posting status"
              options={LIVENESS_OPTIONS}
              selected={filters.livenesses}
              onChange={(values) => set('livenesses', values)}
            />

            <ToggleChips
              label="Risk level"
              options={RISK_OPTIONS}
              selected={filters.riskLevels}
              onChange={(values) => set('riskLevels', values)}
            />

            <ToggleChips
              label="Company confidence"
              options={COMPANY_CONFIDENCE_OPTIONS}
              selected={filters.companyConfidences}
              onChange={(values) => set('companyConfidences', values)}
            />
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-border pt-3">
            <label className="flex items-center gap-2 text-[11px] text-muted-foreground">
              <input
                type="checkbox"
                className="h-4 w-4 border border-border-strong bg-input accent-primary"
                checked={filters.includeUnknownExperience}
                onChange={(event) =>
                  set('includeUnknownExperience', event.target.checked)
                }
              />
              Unknown experience
            </label>
            <label className="flex items-center gap-2 text-[11px] text-muted-foreground">
              <input
                type="checkbox"
                className="h-4 w-4 border border-border-strong bg-input accent-primary"
                checked={filters.includeUnknownSalary}
                onChange={(event) =>
                  set('includeUnknownSalary', event.target.checked)
                }
              />
              Unknown salary
            </label>
            <label className="flex items-center gap-2 text-[11px] text-muted-foreground">
              <input
                type="checkbox"
                className="h-4 w-4 border border-border-strong bg-input accent-primary"
                checked={filters.includeUnknownDates}
                onChange={(event) =>
                  set('includeUnknownDates', event.target.checked)
                }
              />
              Unknown date
            </label>
            <label className="flex items-center gap-2 text-[11px] text-muted-foreground">
              <input
                type="checkbox"
                className="h-4 w-4 border border-border-strong bg-input accent-primary"
                checked={filters.includeUnknownLocation}
                onChange={(event) =>
                  set('includeUnknownLocation', event.target.checked)
                }
              />
              Unknown location
            </label>
            <label className="flex items-center gap-2 text-[11px] text-muted-foreground">
              <input
                type="checkbox"
                className="h-4 w-4 border border-border-strong bg-input accent-primary"
                checked={filters.hideAgencies}
                onChange={(event) =>
                  set('hideAgencies', event.target.checked)
                }
              />
              Hide staffing agencies
            </label>
            <label className="flex items-center gap-2 text-[11px] text-muted-foreground">
              <input
                type="checkbox"
                className="h-4 w-4 border border-border-strong bg-input accent-primary"
                checked={filters.hasJd}
                onChange={(event) => set('hasJd', event.target.checked)}
              />
              Has a job description
            </label>
            <label className="flex items-center gap-2 text-[11px] text-muted-foreground">
              <input
                type="checkbox"
                className="h-4 w-4 border border-border-strong bg-input accent-primary"
                checked={filters.newOnly}
                onChange={(event) => set('newOnly', event.target.checked)}
              />
              Only new in this search
            </label>
            {active > 0 ? (
              <button
                type="button"
                onClick={onClear}
                className="ml-auto inline-flex items-center gap-1 border border-border px-2 py-1 text-[10px] font-medium text-muted-foreground hover:bg-muted hover:text-foreground"
              >
                <RotateCcw className="h-3 w-3" />
                Clear all filters
              </button>
            ) : null}
          </div>
        </div>
      ) : null}
    </div>
  )
}
