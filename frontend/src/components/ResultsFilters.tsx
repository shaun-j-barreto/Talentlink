import { Filter, RotateCcw, Search, X } from 'lucide-react'

import type {
  EmploymentType,
  JobStatus,
  SortOrder,
  WorkMode,
} from '@/api/types'
import { Input, Select } from '@/components/ui/input'
import { platformStyle } from '@/lib/platforms'
import { cn } from '@/lib/utils'

export type PostedWithin = 'any' | '24h' | '3d' | '7d' | '30d' | 'custom'

export interface ResultFilterState {
  sort: SortOrder
  platform: string
  status: JobStatus | ''
  q: string
  company: string
  location: string
  experienceMin: string
  experienceMax: string
  salaryMin: string
  salaryMax: string
  includeUnknown: boolean
  workMode: WorkMode | ''
  employmentType: EmploymentType | ''
  postedWithin: PostedWithin
  postedFrom: string
  postedTo: string
  minScore: number
  hasJd: boolean
  newOnly: boolean
}

export function defaultResultFilters(): ResultFilterState {
  return {
    sort: 'newest',
    platform: '',
    status: '',
    q: '',
    company: '',
    location: '',
    experienceMin: '',
    experienceMax: '',
    salaryMin: '',
    salaryMax: '',
    includeUnknown: false,
    workMode: '',
    employmentType: '',
    postedWithin: 'any',
    postedFrom: '',
    postedTo: '',
    minScore: 0,
    hasJd: false,
    newOnly: false,
  }
}

const STATUS_OPTIONS: { value: JobStatus | ''; label: string }[] = [
  { value: '', label: 'All statuses' },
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

const WORK_MODE_OPTIONS: { value: WorkMode | ''; label: string }[] = [
  { value: '', label: 'Any work mode' },
  { value: 'remote', label: 'Remote' },
  { value: 'hybrid', label: 'Hybrid' },
  { value: 'onsite', label: 'On-site' },
  { value: 'unknown', label: 'Unknown' },
]

const EMPLOYMENT_OPTIONS: { value: EmploymentType | ''; label: string }[] = [
  { value: '', label: 'Any type' },
  { value: 'full-time', label: 'Full-time' },
  { value: 'contract', label: 'Contract' },
  { value: 'internship', label: 'Internship' },
  { value: 'part-time', label: 'Part-time' },
  { value: 'unknown', label: 'Unknown' },
]

export function activeFilterCount(filters: ResultFilterState): number {
  let count = 0
  if (filters.platform) count += 1
  if (filters.status) count += 1
  if (filters.q.trim()) count += 1
  if (filters.company.trim()) count += 1
  if (filters.location.trim()) count += 1
  if (filters.experienceMin.trim() || filters.experienceMax.trim()) count += 1
  if (filters.salaryMin.trim() || filters.salaryMax.trim()) count += 1
  if (filters.includeUnknown) count += 1
  if (filters.workMode) count += 1
  if (filters.employmentType) count += 1
  if (filters.postedWithin !== 'any') count += 1
  if (filters.minScore > 0) count += 1
  if (filters.hasJd) count += 1
  if (filters.newOnly) count += 1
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
          aria-label="Filter by portal"
          className="h-8 w-auto min-w-28 text-xs"
          value={filters.platform}
          onChange={(event) => set('platform', event.target.value)}
        >
          <option value="">All portals</option>
          {platforms.map((item) => (
            <option key={item} value={item}>
              {platformStyle(item).label}
            </option>
          ))}
        </Select>

        <Select
          aria-label="Filter by status"
          className={cn(
            'h-8 w-auto min-w-28 text-xs',
            filters.status && 'border-primary text-primary',
          )}
          value={filters.status}
          onChange={(event) =>
            set('status', event.target.value as JobStatus | '')
          }
        >
          {STATUS_OPTIONS.map((item) => (
            <option key={item.value} value={item.value}>
              {item.label}
            </option>
          ))}
        </Select>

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
                Work mode
              </label>
              <Select
                aria-label="Filter by work mode"
                className="mt-1 h-8 text-xs"
                value={filters.workMode}
                onChange={(event) =>
                  set('workMode', event.target.value as WorkMode | '')
                }
              >
                {WORK_MODE_OPTIONS.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </Select>
            </div>

            <div>
              <label className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
                Employment type
              </label>
              <Select
                aria-label="Filter by employment type"
                className="mt-1 h-8 text-xs"
                value={filters.employmentType}
                onChange={(event) =>
                  set(
                    'employmentType',
                    event.target.value as EmploymentType | '',
                  )
                }
              >
                {EMPLOYMENT_OPTIONS.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </Select>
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
                Company
              </label>
              <Input
                aria-label="Filter by company"
                className="mt-1 h-8 text-xs"
                placeholder="Company name"
                value={filters.company}
                onChange={(event) => set('company', event.target.value)}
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
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-border pt-3">
            <label className="flex items-center gap-2 text-[11px] text-muted-foreground">
              <input
                type="checkbox"
                className="h-4 w-4 border border-border-strong bg-input accent-primary"
                checked={filters.includeUnknown}
                onChange={(event) =>
                  set('includeUnknown', event.target.checked)
                }
              />
              Include jobs with unknown experience, salary, or date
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
