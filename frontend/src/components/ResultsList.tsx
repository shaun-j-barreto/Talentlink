import { useEffect, useMemo, useRef, useState } from 'react'
import { useVirtualizer } from '@tanstack/react-virtual'
import {
  Download,
  Inbox,
  Loader2,
  SearchX,
  ServerCrash,
} from 'lucide-react'

import { api } from '@/api/client'
import { useSearchJobs } from '@/api/queries'
import type { JobStatus, JobSummary, SearchOut, SortOrder } from '@/api/types'
import { Button } from '@/components/ui/button'
import { EmptyState } from '@/components/ui/feedback'
import { formatCount } from '@/lib/format'
import { cn } from '@/lib/utils'
import { FilterBar } from './FilterBar'
import { JobCard } from './JobCard'

export function ResultsList({
  search,
  selectedJobId,
  onSelectJob,
}: {
  search: SearchOut
  selectedJobId: number | null
  onSelectJob: (job: JobSummary) => void
}) {
  const [sort, setSort] = useState<SortOrder>('newest')
  const [platform, setPlatform] = useState('')
  const [status, setStatus] = useState<JobStatus | ''>('')
  const [q, setQ] = useState('')
  const scrollRef = useRef<HTMLDivElement>(null)

  const jobs = useSearchJobs(search.id, sort, platform, status)
  const items = useMemo(
    () => (jobs.data?.pages ?? []).flatMap((page) => page.items),
    [jobs.data],
  )
  const needle = q.trim().toLowerCase()
  const rows = useMemo(() => {
    if (!needle) return items
    return items.filter((job) =>
      [job.title, job.company, job.location, job.salary, job.employment_type]
        .filter(Boolean)
        .some((value) => String(value).toLowerCase().includes(needle)),
    )
  }, [items, needle])

  const total = jobs.data?.pages[0]?.total ?? 0

  useEffect(() => {
    // The run manager writes results after the initial query fires. Refresh
    // whenever the search's counts change or the run settles.
    if (search.status === 'queued' || search.status === 'running') return
    void jobs.refetch()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search.status, search.result_count])

  const virtualizer = useVirtualizer({
    count: rows.length,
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

  const active = search.status === 'queued' || search.status === 'running'
  const hasFilters = platform !== '' || status !== '' || needle !== ''

  return (
    <section className="flex min-h-0 flex-col overflow-hidden rounded-xl border border-border bg-card shadow-sm">
      <div className="flex items-center justify-between gap-2 border-b border-border px-3 py-2">
        <div className="flex items-baseline gap-2">
          <h2 className="text-xs font-semibold text-slate-800">Results</h2>
          {search.result_count > 0 ? (
            <span className="text-[10px] text-muted-foreground">
              {formatCount(search.result_count, 'job')} matched
              {search.new_count > 0 ? ` · ${search.new_count} new` : ''}
            </span>
          ) : null}
        </div>
        <a
          href={api.exportUrl(search.id, {
            ...(platform ? { platform } : {}),
            ...(status ? { status } : {}),
          })}
          className="inline-flex items-center gap-1 rounded px-1.5 py-1 text-[10px] font-medium text-slate-500 transition hover:bg-muted hover:text-slate-800"
          title="Download the current results as CSV"
        >
          <Download className="h-3 w-3" />
          CSV
        </a>
      </div>

      <FilterBar
        total={total}
        sort={sort}
        onSort={setSort}
        platform={platform}
        onPlatform={setPlatform}
        platforms={search.params.platforms}
        status={status}
        onStatus={setStatus}
        q={q}
        onQ={setQ}
      />

      <div
        ref={scrollRef}
        onScroll={handleScroll}
        className="h-[62vh] min-h-[420px] overflow-y-auto scrollbar-thin"
      >
        {jobs.isLoading ? (
          <div className="space-y-px">
            {Array.from({ length: 7 }).map((_, index) => (
              <div
                key={index}
                className="border-b border-border/60 px-3 py-3"
              >
                <div className="flex gap-2.5">
                  <div className="skeleton h-9 w-9 rounded-lg" />
                  <div className="flex-1 space-y-2">
                    <div className="skeleton h-3.5 w-2/3 rounded" />
                    <div className="skeleton h-2.5 w-1/3 rounded" />
                    <div className="skeleton h-2.5 w-1/2 rounded" />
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
        ) : rows.length === 0 ? (
          hasFilters ? (
            <EmptyState
              icon={<SearchX className="h-5 w-5" />}
              title="No jobs match these filters"
              description="Clear the filters to see everything that was collected for this search."
              action={
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setPlatform('')
                    setStatus('')
                    setQ('')
                  }}
                >
                  Clear filters
                </Button>
              }
            />
          ) : active ? (
            <EmptyState
              icon={<Loader2 className="h-5 w-5 animate-spin" />}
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
              const job = rows[virtualRow.index]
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
          <div className="flex items-center justify-center gap-2 py-2 text-[10px] text-slate-400">
            <Loader2 className="h-3 w-3 animate-spin" />
            Loading more…
          </div>
        ) : null}
      </div>

      <div className="flex items-center justify-between border-t border-border px-3 py-1.5 text-[10px] text-muted-foreground">
        <span>
          {rows.length} shown
          {needle ? ` (filtered from ${items.length})` : ''}
        </span>
        <span className={cn('tabular-nums', active && 'text-indigo-600')}>
          {active ? 'updating live' : `${total} total`}
        </span>
      </div>
    </section>
  )
}
