import {
  AlertTriangle,
  Ban,
  CheckCircle2,
  CircleDashed,
  Loader2,
  LogIn,
  SkipForward,
  XCircle,
} from 'lucide-react'

import type { PlatformRun, PlatformRunStatus, SearchOut } from '@/api/types'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { formatRecency, SEARCH_STATUS } from '@/lib/format'
import { platformStyle } from '@/lib/platforms'
import { cn } from '@/lib/utils'

const RUN_STATUS: Record<
  PlatformRunStatus,
  { label: string; className: string }
> = {
  pending: { label: 'Waiting', className: 'text-slate-400' },
  running: { label: 'Scanning', className: 'text-indigo-600' },
  ok: { label: 'Done', className: 'text-emerald-600' },
  error: { label: 'Failed', className: 'text-rose-600' },
  needs_login: { label: 'Login needed', className: 'text-amber-600' },
  skipped: { label: 'Skipped', className: 'text-slate-400' },
  cancelled: { label: 'Cancelled', className: 'text-slate-400' },
}

function RunIcon({ status }: { status: PlatformRunStatus }) {
  switch (status) {
    case 'running':
      return <Loader2 className="h-3.5 w-3.5 animate-spin" />
    case 'ok':
      return <CheckCircle2 className="h-3.5 w-3.5" />
    case 'error':
      return <XCircle className="h-3.5 w-3.5" />
    case 'needs_login':
      return <LogIn className="h-3.5 w-3.5" />
    case 'skipped':
      return <SkipForward className="h-3.5 w-3.5" />
    case 'cancelled':
      return <Ban className="h-3.5 w-3.5" />
    case 'pending':
    default:
      return <CircleDashed className="h-3.5 w-3.5" />
  }
}

function PlatformRow({ run }: { run: PlatformRun }) {
  const style = platformStyle(run.platform)
  const status = RUN_STATUS[run.status]
  const active = run.status === 'running'
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border border-border/70 bg-white px-3 py-2">
      <span className={cn('flex items-center gap-1.5 text-[11px] font-medium', status.className)}>
        <RunIcon status={run.status} />
        <span className="text-slate-700">{style.label}</span>
      </span>
      <span className={cn('text-[10px] font-medium', status.className)}>
        {status.label}
      </span>
      <span className="ml-auto flex items-center gap-3 text-[10px] tabular-nums text-slate-500">
        <span>
          <span className="font-semibold text-slate-700">{run.jobs_found}</span>{' '}
          found
        </span>
        <span>
          <span className="font-semibold text-slate-700">{run.jobs_matched}</span>{' '}
          kept
        </span>
        {run.pages_fetched > 0 ? <span>{run.pages_fetched}p</span> : null}
      </span>
      {active ? (
        <div className="h-0.5 w-full overflow-hidden rounded-full bg-indigo-100">
          <div className="h-full w-2/3 animate-pulse rounded-full bg-indigo-500" />
        </div>
      ) : null}
      {run.error ? (
        <p
          className={cn(
            'w-full text-[10px] leading-relaxed',
            run.status === 'needs_login' ? 'text-amber-700' : 'text-slate-500',
          )}
        >
          {run.status === 'needs_login' ? (
            <AlertTriangle className="mr-1 inline h-3 w-3" />
          ) : null}
          {run.error}
        </p>
      ) : null}
    </div>
  )
}

export function RunProgress({
  search,
  onCancel,
  cancelling = false,
}: {
  search: SearchOut
  onCancel?: () => void
  cancelling?: boolean
}) {
  const badge = SEARCH_STATUS[search.status]
  const total = search.platforms.length
  const finished = search.platforms.filter((run) =>
    ['ok', 'error', 'needs_login', 'skipped', 'cancelled'].includes(run.status),
  ).length
  const active = search.status === 'queued' || search.status === 'running'
  const percent = total === 0 ? 100 : Math.round((finished / total) * 100)
  const toasts = search.platforms.filter(
    (run) => run.status === 'needs_login' || run.error,
  )

  return (
    <section className="rounded-xl border border-border bg-card p-4 shadow-sm">
      <div className="flex flex-wrap items-center gap-2">
        <span
          className={cn(
            'inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-semibold',
            badge.className,
          )}
        >
          <span className={cn('h-1.5 w-1.5 rounded-full', badge.dot)} />
          {badge.label}
        </span>
        <p className="min-w-0 truncate text-xs font-medium text-slate-700">
          {search.params.keywords.join(', ')}
          {search.params.location ? ` · ${search.params.location}` : ''}
        </p>
        <span className="text-[10px] text-muted-foreground">
          {formatRecency(search.params.recency)}
        </span>
        <span className="ml-auto text-[10px] tabular-nums text-slate-500">
          {search.result_count} kept
          {search.new_count > 0 ? ` · ${search.new_count} new` : ''}
        </span>
        {active && onCancel ? (
          <Button
            variant="outline"
            size="sm"
            onClick={onCancel}
            disabled={cancelling}
          >
            {cancelling ? <Loader2 className="h-3 w-3 animate-spin" /> : <Ban className="h-3 w-3" />}
            Stop
          </Button>
        ) : null}
      </div>

      <div className="mt-2 flex items-center gap-2">
        <div className="h-1 flex-1 overflow-hidden rounded-full bg-muted">
          <div
            className={cn(
              'h-full rounded-full bg-indigo-500 transition-all duration-500',
              active && 'bg-gradient-to-r from-indigo-500 to-sky-400',
            )}
            style={{ width: `${percent}%` }}
          />
        </div>
        <span className="text-[10px] tabular-nums text-muted-foreground">
          {finished}/{total} portals
        </span>
      </div>

      {total > 0 ? (
        <div className="mt-3 grid gap-1.5 sm:grid-cols-2">
          {search.platforms.map((run) => (
            <PlatformRow key={run.id} run={run} />
          ))}
        </div>
      ) : null}

      {search.error ? (
        <p className="mt-2 rounded-md bg-rose-50 px-2.5 py-1.5 text-[11px] text-rose-700">
          {search.error}
        </p>
      ) : null}

      {toasts.length > 0 ? (
        <div className="mt-2 space-y-1">
          {toasts.map((run) => (
            <p
              key={`${run.id}-note`}
              className="flex items-start gap-1.5 text-[10px] leading-relaxed text-amber-700"
            >
              <Badge variant="warning" className="mt-0.5 shrink-0">
                {platformStyle(run.platform).label}
              </Badge>
              {run.status === 'needs_login'
                ? 'Sign in once in a headed browser when this adapter is enabled.'
                : run.error}
            </p>
          ))}
        </div>
      ) : null}
    </section>
  )
}
