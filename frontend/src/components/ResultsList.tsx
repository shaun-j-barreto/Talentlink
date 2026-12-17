import { useEffect, useMemo, useRef, useState } from 'react'
import { useVirtualizer } from '@tanstack/react-virtual'
import {
  Download,
  Inbox,
  Loader2,
  SearchX,
  ServerCrash,
  SlidersHorizontal,
} from 'lucide-react'

import { api } from '@/api/client'
import { useSearchJobs } from '@/api/queries'
import type { JobQuery, JobSummary, SearchOut } from '@/api/types'
import { Button } from '@/components/ui/button'
import { EmptyState } from '@/components/ui/feedback'
import { formatCount } from '@/lib/format'
import { cn } from '@/lib/utils'
import { JobCard } from './JobCard'
import {
  activeFilterCount,
  defaultResultFilters,
  ResultsFilters,
  type ResultFilterState,
} from './ResultsFilters'

function useDebouncedValue<T>(value: T, delay = 250): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value), delay)
    return () => window.clearTimeout(timer)
  }, [value, delay])
  return debounced
}

function optionalInt(value: string): number | null {
  if (value.trim() === '') return null
  const parsed = Number(value)
  return Number.isFinite(parsed) ? Math.max(0, Math.round(parsed)) : null
}

function optionalFloat(value: string): number | null {
  if (value.trim() === '') return null
  const parsed = Number(value)
  return Number.isFinite(parsed) ? Math.max(0, parsed) : null
}

const POSTED_HOURS: Record<string, number | null> = {
  '24h': 24,
  '3d': 72,
  '7d': 168,
  '30d': 720,
}

function splitList(value: string): string[] {
  return value
    .split(/[,\n]/)
    .map((item) => item.trim())
    .filter(Boolean)
}

function queryFromFilters(filters: ResultFilterState): JobQuery {
  const seenWithin = optionalInt(filters.seenWithinDays)
  return {
    sort: filters.sort,
    platforms: filters.platforms.length ? filters.platforms : null,
    statuses: filters.statuses.length ? filters.statuses : null,
    q: filters.q.trim() || null,
    company: filters.company.trim() || null,
    company_match: filters.companyMatch,
    company_exclude: splitList(filters.companyExclude),
    location: filters.location.trim() || null,
    experience_min: optionalInt(filters.experienceMin),
    experience_max: optionalInt(filters.experienceMax),
    salary_min: optionalFloat(filters.salaryMin),
    salary_max: optionalFloat(filters.salaryMax),
    include_unknown_experience: filters.includeUnknownExperience,
    include_unknown_salary: filters.includeUnknownSalary,
    include_unknown_dates: filters.includeUnknownDates,
    include_unknown_location: filters.includeUnknownLocation,
    work_modes: filters.workModes.length ? filters.workModes : null,
    employment_types: filters.employmentTypes.length
      ? filters.employmentTypes
      : null,
    has_jd: filters.hasJd ? true : null,
    jd_status: filters.jdStatuses.length ? filters.jdStatuses : null,
    apply_type: filters.applyTypes.length ? filters.applyTypes : null,
    posted_confidence: filters.postedConfidences.length
      ? filters.postedConfidences
      : null,
    liveness: filters.livenesses.length ? filters.livenesses : null,
    risk_level: filters.riskLevels.length ? filters.riskLevels : null,
    company_confidence: filters.companyConfidences.length
      ? filters.companyConfidences
      : null,
    hide_agencies: filters.hideAgencies,
    new_only: filters.newOnly,
    posted_within_hours:
      filters.postedWithin === 'custom'
        ? null
        : (POSTED_HOURS[filters.postedWithin] ?? null),
    posted_from:
      filters.postedWithin === 'custom'
        ? filters.postedFrom || null
        : null,
    posted_to:
      filters.postedWithin === 'custom' ? filters.postedTo || null : null,
    seen_within_days: seenWithin && seenWithin > 0 ? seenWithin : null,
    min_score: filters.minScore > 0 ? filters.minScore : null,
  }
}

function exportParams(query: JobQuery): Record<string, string | string[]> {
  const params: Record<string, string | string[]> = {}
  for (const [key, value] of Object.entries(query)) {
    if (key === 'sort' || key === 'limit' || key === 'offset') continue
    if (value === undefined || value === null || value === '') continue
    if (Array.isArray(value)) {
      if (value.length) params[key] = value.map(String)
      continue
    }
    params[key] = String(value)
  }
  return params
}

export function ResultsList({
  search,
  selectedJobId,
  onSelectJob,
}: {
  search: SearchOut
  selectedJobId: number | null
  onSelectJob: (job: JobSummary) => void
}) {
  const [draft, setDraft] = useState<ResultFilterState>(defaultResultFilters)
  const [expanded, setExpanded] = useState(false)
  const filters = useDebouncedValue(draft)
  const query = useMemo(() => queryFromFilters(filters), [filters])
  const queryKey = useMemo(() => JSON.stringify(query), [query])
  const scrollRef = useRef<HTMLDivElement>(null)

  const jobs = useSearchJobs(search.id, query)
  const items = useMemo(
    () => (jobs.data?.pages ?? []).flatMap((page) => page.items),
    [jobs.data],
  )

  const total = jobs.data?.pages[0]?.total ?? 0
  const active = activeFilterCount(draft)

  useEffect(() => {
    // The run manager writes results after the initial query fires. Refresh
    // whenever the search's counts change or the run settles.
    if (search.status === 'queued' || search.status === 'running') return
    void jobs.refetch()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search.status, search.result_count])

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: 0 })
  }, [queryKey])

  const virtualizer = useVirtualizer({
    count: items.length,
    getScrollElement: () => scrollRef.current,
    estimateSize: () => 118,
    overscan: 6,
  })

  const handleScroll = () => {
    const element = scrollRef.current
    if (!element) return
    const nearBottom =
      element.scrollTop + element.clientHeight >= element.scrollHeight - 320
    if (nearBottom && jobs.hasNextPage && !jobs.isFetchingNextPage) {
      void jobs.fetchNextPage()
    }
  }

  const running = search.status === 'queued' || search.status === 'running'
  const filterParams = useMemo(() => exportParams(query), [query])

  return (
    <section className="flex min-h-0 flex-col overflow-hidden border border-border bg-card">
      <div className="flex items-center justify-between gap-2 border-b border-border px-3 py-2">
        <div className="flex items-baseline gap-2">
          <h2 className="text-xs font-semibold text-foreground">Results</h2>
          {search.result_count > 0 ? (
            <span className="text-[10px] text-muted-foreground">
              {formatCount(search.result_count, 'job')} matched
              {search.new_count > 0 ? ` · ${search.new_count} new` : ''}
            </span>
          ) : null}
        </div>
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => setExpanded((value) => !value)}
            aria-expanded={expanded}
            className={cn(
              'inline-flex h-6 items-center gap-1.5 border px-2 text-[10px] font-medium',
              active > 0
                ? 'border-primary bg-accent text-accent-foreground'
                : 'border-border text-muted-foreground hover:bg-muted hover:text-foreground',
            )}
          >
            <SlidersHorizontal className="h-3 w-3" />
            Filters
            {active > 0 ? (
              <span className="border border-primary px-1 tabular-nums">
                {active}
              </span>
            ) : null}
          </button>
          <a
            href={api.exportUrl(search.id, filterParams)}
            className="inline-flex items-center gap-1 px-1.5 py-1 text-[10px] font-medium text-muted-foreground hover:bg-muted hover:text-foreground"
            title="Download the current results as CSV"
          >
            <Download className="h-3 w-3" />
            CSV
          </a>
        </div>
      </div>

      <ResultsFilters
        total={total}
        filters={draft}
        platforms={search.params.platforms}
        expanded={expanded}
        onChange={setDraft}
        onClear={() => setDraft(defaultResultFilters())}
      />

      <div
        ref={scrollRef}
        onScroll={handleScroll}
        className="h-[62vh] min-h-[420px] overflow-y-auto scrollbar-thin"
      >
        {jobs.isLoading ? (
          <div className="space-y-px">
            {Array.from({ length: 7 }).map((_, index) => (
              <div key={index} className="border-b border-border px-3 py-3">
                <div className="flex gap-2.5">
                  <div className="skeleton h-9 w-9" />
                  <div className="flex-1 space-y-2">
                    <div className="skeleton h-3.5 w-2/3" />
                    <div className="skeleton h-2.5 w-1/3" />
                    <div className="skeleton h-2.5 w-1/2" />
                  </div>
                </div>
              </div>
            ))}
          </div>
        ) : jobs.isError ? (
          <EmptyState
            icon={<ServerCrash className="h-5 w-5" />}
            title="Could not load results"
            description="The local API did not respond. Check that the backend is running, then retry."
            action={
              <Button variant="outline" size="sm" onClick={() => jobs.refetch()}>
                Retry
              </Button>
            }
          />
        ) : items.length === 0 ? (
          active > 0 ? (
            <EmptyState
              icon={<SearchX className="h-5 w-5" />}
              title="No jobs match these filters"
              description="Clear the filters to see everything that was collected for this search."
              action={
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setDraft(defaultResultFilters())}
                >
                  Clear filters
                </Button>
              }
            />
          ) : running ? (
            <EmptyState
              icon={<Loader2 className="h-5 w-5" />}
              title="Scanning portals"
              description="Results appear here as each portal finishes. You can open a job as soon as it arrives."
            />
          ) : (
            <EmptyState
              icon={<Inbox className="h-5 w-5" />}
              title="Nothing matched this search"
              description="Try broader keywords, a longer date range, or fewer filters. The demo portal returns sample jobs so you can explore the app."
            />
          )
        ) : (
          <div
            className="relative w-full"
            style={{ height: `${virtualizer.getTotalSize()}px` }}
          >
            {virtualizer.getVirtualItems().map((virtualRow) => {
              const job = items[virtualRow.index]
              if (!job) return null
              return (
                <div
                  key={job.id}
                  data-index={virtualRow.index}
                  ref={virtualizer.measureElement}
                  className="absolute left-0 top-0 w-full"
                  style={{ transform: `translateY(${virtualRow.start}px)` }}
                >
                  <JobCard
                    job={job}
                    selected={job.id === selectedJobId}
                    onSelect={onSelectJob}
                  />
                </div>
              )
            })}
          </div>
        )}

        {jobs.isFetchingNextPage ? (
          <div className="flex items-center justify-center gap-2 py-2 text-[10px] text-muted-foreground">
            <Loader2 className="h-3 w-3" />
            Loading more…
          </div>
        ) : null}
      </div>

      <div className="flex items-center justify-between border-t border-border px-3 py-1.5 text-[10px] text-muted-foreground">
        <span>
          {items.length} shown
          {active > 0 ? ' · filtered' : ''}
        </span>
        <span className={cn('tabular-nums', running && 'text-primary')}>
          {running ? 'updating live' : `${total} total`}
        </span>
      </div>
    </section>
  )
}
