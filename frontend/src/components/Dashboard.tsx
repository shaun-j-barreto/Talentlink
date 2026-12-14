import { useCallback, useEffect, useRef, useState } from 'react'
import {
  ArrowRight,
  Bookmark,
  Database,
  Globe2,
  Lock,
  Plus,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'

import { ApiError } from '@/api/client'
import {
  useAppSettings,
  useCancelSearch,
  useCreateSearch,
  useSearch,
} from '@/api/queries'
import { useQueryClient } from '@tanstack/react-query'
import type { JobSummary, SearchParams } from '@/api/types'
import { useSearchEvents } from '@/api/use-search-events'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { formatRecency } from '@/lib/format'
import { useUiStore } from '@/stores/ui'
import { JobDetail } from './JobDetail'
import { ResultsList } from './ResultsList'
import { RunProgress } from './RunProgress'
import { SearchForm, formFromParams } from './SearchForm'
import { SearchHistory } from './SearchHistory'

function useMediaQuery(query: string): boolean {
  const [matches, setMatches] = useState(
    () => typeof window !== 'undefined' && window.matchMedia(query).matches,
  )
  useEffect(() => {
    const mql = window.matchMedia(query)
    const update = () => setMatches(mql.matches)
    update()
    mql.addEventListener('change', update)
    return () => mql.removeEventListener('change', update)
  }, [query])
  return matches
}

function IntroPanel() {
  const items = [
    {
      icon: Globe2,
      title: 'Scan selected portals',
      body: 'One search fans out to the portals you pick and collects listings locally.',
    },
    {
      icon: Sparkles,
      title: 'Dedupe and rank',
      body: 'Results are scored against your keywords, skills, location, and freshness.',
    },
    {
      icon: Bookmark,
      title: 'Keep a private shortlist',
      body: 'Save, hide, or mark jobs as applied, and add notes only you can read.',
    },
    {
      icon: ShieldCheck,
      title: 'No applications, ever',
      body: 'TalentLink opens the original posting. It never fills forms or uploads a resume.',
    },
  ]

  return (
    <section className="rounded-xl border border-border bg-card p-5 shadow-sm">
      <h2 className="text-sm font-semibold text-slate-900">
        A quieter way to job hunt
      </h2>
      <p className="mt-1 max-w-lg text-xs leading-relaxed text-muted-foreground">
        Search Naukri for live listings, or switch to the demo portal for a
        deterministic offline walkthrough. Results are ranked locally and open
        the original posting.
      </p>
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        {items.map((item) => (
          <div
            key={item.title}
            className="rounded-lg border border-border/70 bg-muted/30 p-3"
          >
            <div className="flex items-center gap-1.5">
              <item.icon className="h-3.5 w-3.5 text-indigo-500" />
              <p className="text-[11px] font-semibold text-slate-700">
                {item.title}
              </p>
            </div>
            <p className="mt-1 text-[10.5px] leading-relaxed text-muted-foreground">
              {item.body}
            </p>
          </div>
        ))}
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-border pt-3 text-[10px] text-muted-foreground">
        <Badge variant="success">
          <Lock className="h-2.5 w-2.5" />
          Local only
        </Badge>
        <span className="inline-flex items-center gap-1">
          <Database className="h-3 w-3" />
          SQLite on this machine
        </span>
        <span className="inline-flex items-center gap-1">
          <ShieldCheck className="h-3 w-3" />
          Binds to 127.0.0.1
        </span>
      </div>
    </section>
  )
}

export function Dashboard() {
  const settings = useAppSettings()
  const activeSearchId = useUiStore((state) => state.activeSearchId)
  const selectedJobId = useUiStore((state) => state.selectedJobId)
  const setActiveSearch = useUiStore((state) => state.setActiveSearch)
  const selectJob = useUiStore((state) => state.selectJob)
  const pushToast = useUiStore((state) => state.pushToast)

  const search = useSearch(activeSearchId)
  const create = useCreateSearch()
  const cancel = useCancelSearch()
  const queryClient = useQueryClient()
  const isDesktop = useMediaQuery('(min-width: 1024px)')
  const [showForm, setShowForm] = useState(activeSearchId === null)
  const [initialForm, setInitialForm] = useState<SearchParams | null>(null)
  const notified = useRef<Set<string>>(new Set())

  useSearchEvents(activeSearchId, (event) => {
    if (
      event.type === 'platform.done' ||
      event.type === 'run.done' ||
      event.type === 'snapshot'
    ) {
      void queryClient.invalidateQueries({
        queryKey: ['jobs', activeSearchId],
      })
    }
    if (event.type === 'run.done') {
      void queryClient.invalidateQueries({ queryKey: ['searches'] })
      if (!notified.current.has(event.search_id)) {
        notified.current.add(event.search_id)
        const counts = Object.entries(event.counts)
          .filter(([, value]) => value > 0)
          .map(([platform, value]) => `${platform}: ${value}`)
          .join(', ')
        pushToast(
          event.status === 'done'
            ? `Search finished${counts ? ` — ${counts}` : ''}.`
            : event.status === 'partial'
              ? `Search finished with some portals skipped${counts ? ` — ${counts}` : ''}.`
              : event.status === 'cancelled'
                ? 'Search stopped.'
                : `Search failed${event.error ? `: ${event.error}` : '.'}`,
          event.status === 'failed' ? 'error' : 'success',
        )
      }
    }
    if (search.data?.status !== 'done' && search.data?.status !== 'cancelled') {
      void search.refetch()
    }
  })

  const handleSubmit = (params: SearchParams) => {
    create.mutate(params, {
      onSuccess: (created) => {
        setActiveSearch(created.search_id)
        setShowForm(false)
        setInitialForm(null)
        pushToast('Search started. Results stream in as portals finish.', 'info')
      },
      onError: (error) =>
        pushToast(
          error instanceof ApiError ? error.message : 'Could not start the search.',
          'error',
        ),
    })
  }

  const handleSelectJob = useCallback(
    (job: JobSummary) => selectJob(job.id),
    [selectJob],
  )

  const handleRerun = () => {
    if (!search.data) return
    create.mutate(search.data.params, {
      onSuccess: (created) => {
        setActiveSearch(created.search_id)
        pushToast('Re-running the same search.', 'info')
      },
      onError: (error) =>
        pushToast(
          error instanceof ApiError ? error.message : 'Could not start the search.',
          'error',
        ),
    })
  }

  const handleCancel = () => {
    if (!activeSearchId) return
    cancel.mutate(activeSearchId, {
      onSuccess: (result) =>
        pushToast(
          result.cancelled ? 'Stopping the search…' : 'Nothing to cancel.',
          'info',
        ),
      onError: () => pushToast('Could not cancel the search.', 'error'),
    })
  }

  const current = search.data
  const closed = current?.status === 'done' || current?.status === 'partial'
  const running =
    current?.status === 'queued' || current?.status === 'running'

  return (
    <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_400px] xl:grid-cols-[220px_minmax(0,1fr)_440px]">
      <div className="hidden xl:block">
        <div className="sticky top-[4.5rem]">
          <SearchHistory
            activeSearchId={activeSearchId}
            onSelect={(searchId) => {
              setActiveSearch(searchId)
              setShowForm(false)
              setInitialForm(null)
            }}
          />
        </div>
      </div>

      <div className="min-w-0 space-y-3">
        {showForm || !activeSearchId ? (
          <>
            <div className="px-0.5">
              <h1 className="text-lg font-semibold tracking-tight text-slate-900">
                Find your next role, locally
              </h1>
              <p className="mt-0.5 text-xs text-muted-foreground">
                Pick keywords and portals. Every listing is stored on this
                machine and ranked before you see it.
              </p>
            </div>
            <SearchForm
              settings={settings.data}
              initial={initialForm ? formFromParams(initialForm) : undefined}
              busy={create.isPending}
              onSubmit={handleSubmit}
            />
            {!activeSearchId ? <IntroPanel /> : null}
            {activeSearchId && showForm ? (
              <div className="flex justify-end">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setShowForm(false)}
                >
                  Cancel
                </Button>
              </div>
            ) : null}
          </>
        ) : null}

        {current ? (
          <>
            {!showForm ? (
              <div className="flex flex-wrap items-center gap-2 rounded-xl border border-border bg-card px-3 py-2 shadow-sm">
                <div className="min-w-0">
                  <p className="truncate text-[11.5px] font-medium text-slate-800">
                    {current.params.keywords.join(', ')}
                  </p>
                  <p className="text-[10px] text-muted-foreground">
                    {current.params.location ?? 'Anywhere'} ·{' '}
                    {formatRecency(current.params.recency)} ·{' '}
                    {current.params.platforms.length} portal
                    {current.params.platforms.length === 1 ? '' : 's'}
                  </p>
                </div>
                <div className="ml-auto flex items-center gap-1.5">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      setInitialForm(current.params)
                      setShowForm(true)
                    }}
                  >
                    <Plus className="h-3 w-3" />
                    New search
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={handleRerun}
                    disabled={create.isPending || running}
                    title="Run this search again"
                  >
                    <RefreshCw className="h-3 w-3" />
                    Re-run
                  </Button>
                </div>
              </div>
            ) : null}

            <RunProgress
              search={current}
              onCancel={handleCancel}
              cancelling={cancel.isPending}
            />

            {closed && current.result_count > 0 ? (
              <div className="flex items-start gap-2 rounded-lg border border-indigo-100 bg-indigo-50/60 px-3 py-2 text-[10.5px] leading-relaxed text-indigo-800">
                <ArrowRight className="mt-0.5 h-3 w-3 shrink-0" />
                <p>
                  Select a job to read the description. Use{' '}
                  <span className="font-medium">Open on portal</span> when you
                  are ready to apply yourself — TalentLink never submits
                  anything.
                </p>
              </div>
            ) : null}

            <ResultsList
              search={current}
              selectedJobId={selectedJobId}
              onSelectJob={handleSelectJob}
            />
          </>
        ) : activeSearchId && search.isLoading ? (
          <div className="space-y-3">
            <div className="skeleton h-16 rounded-xl" />
            <div className="skeleton h-80 rounded-xl" />
          </div>
        ) : activeSearchId && search.isError ? (
          <div className="rounded-xl border border-rose-200 bg-rose-50 p-5 text-center">
            <p className="text-xs font-medium text-rose-700">
              This search could not be loaded.
            </p>
            <Button
              variant="outline"
              size="sm"
              className="mt-3"
              onClick={() => search.refetch()}
            >
              Retry
            </Button>
          </div>
        ) : null}
      </div>

      {isDesktop ? (
        <aside className="sticky top-[4.5rem] hidden h-[calc(100dvh-6rem)] min-h-[420px] lg:block">
          <JobDetail jobId={selectedJobId} searchId={activeSearchId} />
        </aside>
      ) : null}

      {!isDesktop && selectedJobId !== null ? (
        <div
          className="fixed inset-0 z-40 flex justify-end bg-slate-900/40 p-0 backdrop-blur-[1px] lg:hidden"
          onClick={() => selectJob(null)}
          role="presentation"
        >
          <div
            className="h-full w-full max-w-md animate-fade-up bg-background p-2"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="h-full">
              <JobDetail
                jobId={selectedJobId}
                searchId={activeSearchId}
                onClose={() => selectJob(null)}
              />
            </div>
          </div>
        </div>
      ) : null}
    </div>
  )
}
