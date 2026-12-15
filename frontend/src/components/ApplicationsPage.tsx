import { useEffect, useMemo, useState } from 'react'
import {
  CalendarClock,
  Download,
  ExternalLink,
  Inbox,
  Plus,
  Search,
  Trash2,
  X,
} from 'lucide-react'

import { api, ApiError } from '@/api/client'
import {
  useApplicationSummary,
  useApplications,
  useCreateApplication,
  useDeleteApplication,
  useUpdateApplication,
} from '@/api/queries'
import type {
  Application,
  ApplicationFilters,
  ApplicationInput,
  ApplicationSort,
  ApplicationStage,
} from '@/api/types'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { EmptyState } from '@/components/ui/feedback'
import { Input, Label, Select, Textarea } from '@/components/ui/input'
import { platformStyle } from '@/lib/platforms'
import { cn } from '@/lib/utils'
import { useUiStore } from '@/stores/ui'

const STAGES: { value: ApplicationStage; label: string; tone: string }[] = [
  { value: 'applied', label: 'Applied', tone: 'text-sky-300' },
  { value: 'screening', label: 'Screening', tone: 'text-amber-300' },
  { value: 'interview', label: 'Interview', tone: 'text-violet-300' },
  { value: 'offer', label: 'Offer', tone: 'text-emerald-300' },
  { value: 'rejected', label: 'Rejected', tone: 'text-rose-300' },
  { value: 'withdrawn', label: 'Withdrawn', tone: 'text-muted-foreground' },
]

const STAGE_TONE = Object.fromEntries(
  STAGES.map((stage) => [stage.value, stage.tone]),
) as Record<ApplicationStage, string>

const PLATFORM_OPTIONS = [
  'linkedin',
  'naukri',
  'hirist',
  'indeed',
  'wellfound',
  'glassdoor',
  'instahyre',
  'cutshort',
  'company',
  'referral',
  'other',
]

const SORTS: { value: ApplicationSort; label: string }[] = [
  { value: 'newest', label: 'Newest applied' },
  { value: 'oldest', label: 'Oldest applied' },
  { value: 'company', label: 'Company A–Z' },
  { value: 'follow_up', label: 'Follow-up soonest' },
]

interface FilterState {
  q: string
  stage: ApplicationStage | ''
  platform: string
  sort: ApplicationSort
  followUpDue: boolean
  from: string
  to: string
}

function defaultFilters(): FilterState {
  return {
    q: '',
    stage: '',
    platform: '',
    sort: 'newest',
    followUpDue: false,
    from: '',
    to: '',
  }
}

function useDebouncedValue<T>(value: T, delay = 250): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value), delay)
    return () => window.clearTimeout(timer)
  }, [value, delay])
  return debounced
}

function todayIso(): string {
  return new Date().toLocaleDateString('en-CA')
}

function dateLabel(value: string | null): string {
  if (!value) return '—'
  const date = new Date(`${value}T00:00:00`)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleDateString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

function isOverdue(value: string | null): boolean {
  return Boolean(value && value < todayIso())
}

interface Draft {
  title: string
  company: string
  platform: string
  job_url: string
  location: string
  salary: string
  work_mode: string
  employment_type: string
  experience_text: string
  jd_text: string
  applied_at: string
  stage: ApplicationStage
  follow_up_at: string
  contact: string
  notes: string
}

function emptyDraft(): Draft {
  return {
    title: '',
    company: '',
    platform: 'linkedin',
    job_url: '',
    location: '',
    salary: '',
    work_mode: '',
    employment_type: '',
    experience_text: '',
    jd_text: '',
    applied_at: todayIso(),
    stage: 'applied',
    follow_up_at: '',
    contact: '',
    notes: '',
  }
}

function draftFrom(application: Application): Draft {
  return {
    title: application.title,
    company: application.company ?? '',
    platform: application.platform,
    job_url: application.job_url ?? '',
    location: application.location ?? '',
    salary: application.salary ?? '',
    work_mode: application.work_mode ?? '',
    employment_type: application.employment_type ?? '',
    experience_text: application.experience_text ?? '',
    jd_text: application.jd_text ?? '',
    applied_at: application.applied_at,
    stage: application.stage,
    follow_up_at: application.follow_up_at ?? '',
    contact: application.contact ?? '',
    notes: application.notes ?? '',
  }
}

function toPayload(draft: Draft): ApplicationInput {
  const optional = (value: string) => (value.trim() ? value.trim() : null)
  return {
    title: draft.title.trim(),
    company: optional(draft.company),
    platform: draft.platform,
    job_url: optional(draft.job_url),
    location: optional(draft.location),
    salary: optional(draft.salary),
    work_mode: draft.work_mode ? (draft.work_mode as ApplicationInput['work_mode']) : null,
    employment_type: draft.employment_type
      ? (draft.employment_type as ApplicationInput['employment_type'])
      : null,
    experience_text: optional(draft.experience_text),
    jd_text: optional(draft.jd_text),
    applied_at: draft.applied_at,
    stage: draft.stage,
    follow_up_at: draft.follow_up_at || null,
    contact: optional(draft.contact),
    notes: optional(draft.notes),
  }
}

function StageLabel({ stage }: { stage: string }) {
  const label = STAGES.find((item) => item.value === stage)?.label ?? stage
  return (
    <span
      className={cn(
        'text-[11px] font-medium',
        STAGE_TONE[stage as ApplicationStage] ?? 'text-muted-foreground',
      )}
    >
      {label}
    </span>
  )
}

function ApplicationEditor({
  application,
  onClose,
}: {
  application: Application | null
  onClose: () => void
}) {
  const [draft, setDraft] = useState<Draft>(() =>
    application ? draftFrom(application) : emptyDraft(),
  )
  const [error, setError] = useState<string | null>(null)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const create = useCreateApplication()
  const update = useUpdateApplication()
  const remove = useDeleteApplication()
  const pushToast = useUiStore((state) => state.pushToast)
  const pending = create.isPending || update.isPending || remove.isPending

  const set = <K extends keyof Draft>(key: K, value: Draft[K]) =>
    setDraft((current) => ({ ...current, [key]: value }))

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const save = () => {
    setError(null)
    if (!draft.title.trim()) {
      setError('A role title is required.')
      return
    }
    if (draft.job_url.trim() && !/^https?:\/\//i.test(draft.job_url.trim())) {
      setError('The posting URL must start with http:// or https://.')
      return
    }
    const payload = toPayload(draft)
    const handlers = {
      onSuccess: () => {
        pushToast(
          application ? 'Application updated.' : 'Application added.',
          'success',
        )
        onClose()
      },
      onError: (mutationError: unknown) =>
        setError(
          mutationError instanceof ApiError
            ? mutationError.message
            : 'Could not save this application.',
        ),
    }
    if (application) {
      update.mutate({ id: application.id, patch: payload }, handlers)
    } else {
      create.mutate(payload, handlers)
    }
  }

  return (
    <div
      className="fixed inset-0 z-40 flex justify-end bg-black/75"
      role="presentation"
      onClick={onClose}
    >
      <div
        className="flex h-full w-full max-w-xl flex-col border-l border-border bg-background"
        role="dialog"
        aria-modal="true"
        aria-label={
          application ? 'Edit application' : 'Add application'
        }
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-border px-4 py-3">
          <div>
            <h2 className="text-sm font-semibold text-foreground">
              {application ? 'Edit application' : 'Add application'}
            </h2>
            <p className="text-[10.5px] text-muted-foreground">
              {application
                ? 'Update the stage, follow-up, or notes.'
                : 'Track a job you applied to outside a search.'}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1 text-muted-foreground hover:bg-muted hover:text-foreground"
            aria-label="Close application editor"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="min-h-0 flex-1 space-y-3 overflow-y-auto scrollbar-thin p-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <Label htmlFor="app-title">Role title *</Label>
              <Input
                id="app-title"
                className="mt-1"
                value={draft.title}
                onChange={(event) => set('title', event.target.value)}
                placeholder="Senior Platform Engineer"
              />
            </div>
            <div>
              <Label htmlFor="app-company">Company</Label>
              <Input
                id="app-company"
                className="mt-1"
                value={draft.company}
                onChange={(event) => set('company', event.target.value)}
                placeholder="Acme"
              />
            </div>
            <div>
              <Label htmlFor="app-platform">Platform</Label>
              <Select
                id="app-platform"
                className="mt-1"
                value={draft.platform}
                onChange={(event) => set('platform', event.target.value)}
              >
                {PLATFORM_OPTIONS.map((platform) => (
                  <option key={platform} value={platform}>
                    {platformStyle(platform).label}
                  </option>
                ))}
              </Select>
            </div>
            <div className="sm:col-span-2">
              <Label htmlFor="app-url">Primary posting URL</Label>
              <Input
                id="app-url"
                className="mt-1"
                value={draft.job_url}
                onChange={(event) => set('job_url', event.target.value)}
                placeholder="https://…"
              />
            </div>
            <div>
              <Label htmlFor="app-applied">Applied on</Label>
              <Input
                id="app-applied"
                className="mt-1"
                type="date"
                value={draft.applied_at}
                onChange={(event) => set('applied_at', event.target.value)}
              />
            </div>
            <div>
              <Label htmlFor="app-stage">Stage</Label>
              <Select
                id="app-stage"
                className="mt-1"
                value={draft.stage}
                onChange={(event) =>
                  set('stage', event.target.value as ApplicationStage)
                }
              >
                {STAGES.map((stage) => (
                  <option key={stage.value} value={stage.value}>
                    {stage.label}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label htmlFor="app-follow">Follow-up date</Label>
              <Input
                id="app-follow"
                className="mt-1"
                type="date"
                value={draft.follow_up_at}
                onChange={(event) => set('follow_up_at', event.target.value)}
              />
            </div>
            <div>
              <Label htmlFor="app-contact">Contact</Label>
              <Input
                id="app-contact"
                className="mt-1"
                value={draft.contact}
                onChange={(event) => set('contact', event.target.value)}
                placeholder="Recruiter, referrer, email"
              />
            </div>
            <div>
              <Label htmlFor="app-location">Location</Label>
              <Input
                id="app-location"
                className="mt-1"
                value={draft.location}
                onChange={(event) => set('location', event.target.value)}
                placeholder="Bengaluru / Remote"
              />
            </div>
            <div>
              <Label htmlFor="app-salary">Salary</Label>
              <Input
                id="app-salary"
                className="mt-1"
                value={draft.salary}
                onChange={(event) => set('salary', event.target.value)}
                placeholder="₹25–35 LPA"
              />
            </div>
            <div>
              <Label htmlFor="app-mode">Work mode</Label>
              <Select
                id="app-mode"
                className="mt-1"
                value={draft.work_mode}
                onChange={(event) => set('work_mode', event.target.value)}
              >
                <option value="">Not recorded</option>
                <option value="remote">Remote</option>
                <option value="hybrid">Hybrid</option>
                <option value="onsite">On-site</option>
                <option value="unknown">Unknown</option>
              </Select>
            </div>
            <div>
              <Label htmlFor="app-employment">Employment type</Label>
              <Select
                id="app-employment"
                className="mt-1"
                value={draft.employment_type}
                onChange={(event) =>
                  set('employment_type', event.target.value)
                }
              >
                <option value="">Not recorded</option>
                <option value="full-time">Full-time</option>
                <option value="contract">Contract</option>
                <option value="internship">Internship</option>
                <option value="part-time">Part-time</option>
                <option value="unknown">Unknown</option>
              </Select>
            </div>
            <div className="sm:col-span-2">
              <Label htmlFor="app-experience">Experience</Label>
              <Input
                id="app-experience"
                className="mt-1"
                value={draft.experience_text}
                onChange={(event) =>
                  set('experience_text', event.target.value)
                }
                placeholder="5–8 yrs"
              />
            </div>
            <div className="sm:col-span-2">
              <Label htmlFor="app-jd">Job description</Label>
              <Textarea
                id="app-jd"
                className="mt-1 min-h-40"
                value={draft.jd_text}
                onChange={(event) => set('jd_text', event.target.value)}
                placeholder="Paste the JD here so the tracker stays self-contained."
              />
            </div>
            <div className="sm:col-span-2">
              <Label htmlFor="app-notes">Private notes</Label>
              <Textarea
                id="app-notes"
                className="mt-1"
                value={draft.notes}
                onChange={(event) => set('notes', event.target.value)}
                placeholder="Referral, interview rounds, follow-up context…"
              />
            </div>
          </div>
          {error ? (
            <p className="border border-rose-900 bg-rose-950/40 px-3 py-2 text-xs text-rose-300">
              {error}
            </p>
          ) : null}
        </div>

        <div className="flex flex-wrap items-center gap-2 border-t border-border p-3">
          <Button onClick={save} disabled={pending}>
            {application ? 'Save changes' : 'Add application'}
          </Button>
          {application?.job_url ? (
            <a
              href={application.job_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex h-9 items-center gap-1.5 px-2 text-xs font-medium text-muted-foreground hover:bg-muted hover:text-foreground"
            >
              Open posting
              <ExternalLink className="h-3 w-3" />
            </a>
          ) : null}
          <div className="ml-auto flex items-center gap-2">
            {application ? (
              confirmDelete ? (
                <>
                  <span className="text-[11px] text-muted-foreground">
                    Delete this record?
                  </span>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => setConfirmDelete(false)}
                    disabled={pending}
                  >
                    Cancel
                  </Button>
                  <Button
                    variant="destructive"
                    size="sm"
                    disabled={pending}
                    onClick={() =>
                      remove.mutate(application.id, {
                        onSuccess: () => {
                          pushToast('Application removed.', 'success')
                          onClose()
                        },
                        onError: () =>
                          pushToast(
                            'Could not remove the application.',
                            'error',
                          ),
                      })
                    }
                  >
                    Delete
                  </Button>
                </>
              ) : (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setConfirmDelete(true)}
                  disabled={pending}
                >
                  <Trash2 className="h-3 w-3" />
                  Delete
                </Button>
              )
            ) : null}
          </div>
        </div>
      </div>
    </div>
  )
}

export function ApplicationsPage() {
  const [filters, setFilters] = useState<FilterState>(defaultFilters)
  const debounced = useDebouncedValue(filters)
  const [editor, setEditor] = useState<Application | 'new' | null>(null)
  const summary = useApplicationSummary()

  const query = useMemo<ApplicationFilters>(
    () => ({
      q: debounced.q.trim() || undefined,
      stage: debounced.stage || null,
      platform: debounced.platform || null,
      sort: debounced.sort,
      follow_up_due: debounced.followUpDue || null,
      applied_from: debounced.from || null,
      applied_to: debounced.to || null,
      limit: 200,
    }),
    [debounced],
  )
  const applications = useApplications(query)
  const items = applications.data?.items ?? []
  const total = applications.data?.total ?? 0
  const active = Boolean(
    filters.q ||
      filters.stage ||
      filters.platform ||
      filters.followUpDue ||
      filters.from ||
      filters.to,
  )

  const set = <K extends keyof FilterState>(key: K, value: FilterState[K]) =>
    setFilters((current) => ({ ...current, [key]: value }))

  const stats: {
    label: string
    value: number
    active: boolean
    onClick?: () => void
  }[] = [
    {
      label: 'Total',
      value: summary.data?.total ?? 0,
      onClick: () => setFilters(defaultFilters()),
      active: !active,
    },
    {
      label: 'Active',
      value: summary.data?.active ?? 0,
      active: false,
    },
    {
      label: 'Follow-ups due',
      value: summary.data?.follow_ups_due ?? 0,
      onClick: () => set('followUpDue', true),
      active: filters.followUpDue,
    },
    {
      label: 'Offers',
      value: summary.data?.by_stage.offer ?? 0,
      onClick: () => set('stage', 'offer'),
      active: filters.stage === 'offer',
    },
  ]

  return (
    <div className="mx-auto max-w-5xl space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold tracking-tight text-foreground">
            Applications
          </h1>
          <p className="mt-0.5 text-xs text-muted-foreground">
            Every job you have applied to, with the JD, link, and follow-up in
            one place.
          </p>
        </div>
        <div className="flex items-center gap-1">
          <a
            href={api.applicationsExportUrl(query)}
            className="inline-flex h-8 items-center gap-1.5 px-2 text-xs font-medium text-muted-foreground hover:bg-muted hover:text-foreground"
            title="Download the current applications as CSV"
          >
            <Download className="h-3.5 w-3.5" />
            CSV
          </a>
          <Button size="sm" onClick={() => setEditor('new')}>
            <Plus className="h-3.5 w-3.5" />
            Add application
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-px border border-border bg-border sm:grid-cols-4">
        {stats.map((stat) => {
          const body = (
            <>
              <p className="text-[10px] uppercase tracking-wide text-muted-foreground">
                {stat.label}
              </p>
              <p className="mt-0.5 text-lg font-semibold tabular-nums text-foreground">
                {stat.value}
              </p>
            </>
          )
          const className = cn(
            'bg-card px-3 py-2.5 text-left',
            stat.active && 'bg-accent/40',
            stat.onClick && 'hover:bg-muted/50',
          )
          if (!stat.onClick) {
            return (
              <div key={stat.label} className={className}>
                {body}
              </div>
            )
          }
          return (
            <button
              key={stat.label}
              type="button"
              onClick={stat.onClick}
              className={className}
            >
              {body}
            </button>
          )
        })}
      </div>

      <section className="border border-border bg-card">
        <div className="flex flex-wrap items-center gap-2 border-b border-border px-3 py-2">
          <div className="relative w-full sm:w-64">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3 w-3 -translate-y-1/2 text-muted-foreground" />
            <Input
              value={filters.q}
              onChange={(event) => set('q', event.target.value)}
              placeholder="Company, role, note…"
              className="h-8 pl-7 text-xs"
              aria-label="Search applications"
            />
          </div>
          <Select
            aria-label="Filter applications by stage"
            className="h-8 w-auto min-w-28 text-xs"
            value={filters.stage}
            onChange={(event) =>
              set('stage', event.target.value as ApplicationStage | '')
            }
          >
            <option value="">All stages</option>
            {STAGES.map((stage) => (
              <option key={stage.value} value={stage.value}>
                {stage.label}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Filter applications by platform"
            className="h-8 w-auto min-w-28 text-xs"
            value={filters.platform}
            onChange={(event) => set('platform', event.target.value)}
          >
            <option value="">All platforms</option>
            {PLATFORM_OPTIONS.map((platform) => (
              <option key={platform} value={platform}>
                {platformStyle(platform).label}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Sort applications"
            className="h-8 w-auto min-w-32 text-xs"
            value={filters.sort}
            onChange={(event) =>
              set('sort', event.target.value as ApplicationSort)
            }
          >
            {SORTS.map((sort) => (
              <option key={sort.value} value={sort.value}>
                {sort.label}
              </option>
            ))}
          </Select>
          <label className="inline-flex items-center gap-1.5 text-[11px] text-muted-foreground">
            <input
              type="checkbox"
              className="h-3.5 w-3.5 accent-primary"
              checked={filters.followUpDue}
              onChange={(event) => set('followUpDue', event.target.checked)}
            />
            Due follow-ups
          </label>
          <div className="flex items-center gap-1">
            <Input
              type="date"
              aria-label="Applications applied from"
              className="h-8 w-36 text-xs"
              value={filters.from}
              onChange={(event) => set('from', event.target.value)}
            />
            <span className="text-[10px] text-muted-foreground">to</span>
            <Input
              type="date"
              aria-label="Applications applied to"
              className="h-8 w-36 text-xs"
              value={filters.to}
              onChange={(event) => set('to', event.target.value)}
            />
          </div>
          {active ? (
            <Button
              variant="ghost"
              size="sm"
              className="ml-auto"
              onClick={() => setFilters(defaultFilters())}
            >
              Clear filters
            </Button>
          ) : null}
        </div>

        {applications.isLoading ? (
          <div className="space-y-px">
            {Array.from({ length: 5 }).map((_, index) => (
              <div key={index} className="border-b border-border p-3">
                <div className="skeleton h-4 w-1/3" />
                <div className="skeleton mt-2 h-3 w-1/2" />
              </div>
            ))}
          </div>
        ) : applications.isError ? (
          <EmptyState
            icon={<Inbox className="h-5 w-5" />}
            title="Could not load applications"
            description="The local API did not respond. Check that the backend is running."
            action={
              <Button
                variant="outline"
                size="sm"
                onClick={() => applications.refetch()}
              >
                Retry
              </Button>
            }
          />
        ) : items.length === 0 ? (
          <EmptyState
            icon={<Inbox className="h-5 w-5" />}
            title={active ? 'No applications match' : 'No applications yet'}
            description={
              active
                ? 'Clear the filters to see the full tracker.'
                : 'Mark a search result as applied, or add one manually with its link and JD.'
            }
            action={
              active ? (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setFilters(defaultFilters())}
                >
                  Clear filters
                </Button>
              ) : (
                <Button size="sm" onClick={() => setEditor('new')}>
                  <Plus className="h-3.5 w-3.5" />
                  Add application
                </Button>
              )
            }
          />
        ) : (
          <div>
            {items.map((application) => {
              const style = platformStyle(application.platform)
              return (
                <div
                  key={application.id}
                  role="button"
                  tabIndex={0}
                  onClick={() => setEditor(application)}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter' || event.key === ' ') {
                      event.preventDefault()
                      setEditor(application)
                    }
                  }}
                  className="grid cursor-pointer grid-cols-[minmax(0,1fr)_auto] items-center gap-3 border-b border-border px-3 py-2.5 last:border-b-0 hover:bg-muted/40 focus-visible:outline focus-visible:outline-1 focus-visible:outline-primary sm:grid-cols-[minmax(0,1fr)_120px_110px_100px_28px]"
                >
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <p className="truncate text-xs font-semibold text-foreground">
                        {application.title}
                      </p>
                      <Badge className={cn('border', style.badge)}>
                        <span className={cn('h-1.5 w-1.5', style.dot)} />
                        {style.label}
                      </Badge>
                    </div>
                    <p className="mt-0.5 truncate text-[10.5px] text-muted-foreground">
                      {application.company || 'Company not listed'}
                      {application.location ? ` · ${application.location}` : ''}
                    </p>
                    <div className="mt-1 flex flex-wrap items-center gap-1 sm:hidden">
                      <StageLabel stage={application.stage} />
                      <span className="text-[10px] text-muted-foreground">
                        · {dateLabel(application.applied_at)}
                      </span>
                      {application.follow_up_at ? (
                        <span
                          className={cn(
                            'text-[10px]',
                            isOverdue(application.follow_up_at)
                              ? 'text-rose-300'
                              : 'text-muted-foreground',
                          )}
                        >
                          · follow up {dateLabel(application.follow_up_at)}
                        </span>
                      ) : null}
                    </div>
                  </div>
                  <span className="hidden text-[10.5px] text-muted-foreground sm:block">
                    {dateLabel(application.applied_at)}
                  </span>
                  <span className="hidden sm:block">
                    <StageLabel stage={application.stage} />
                  </span>
                  <span
                    className={cn(
                      'hidden text-[10.5px] sm:block',
                      isOverdue(application.follow_up_at)
                        ? 'font-medium text-rose-300'
                        : 'text-muted-foreground',
                    )}
                  >
                    {application.follow_up_at
                      ? dateLabel(application.follow_up_at)
                      : '—'}
                  </span>
                  {application.job_url ? (
                    <a
                      href={application.job_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      onClick={(event) => event.stopPropagation()}
                      className="hidden p-1 text-muted-foreground hover:text-foreground sm:block"
                      title="Open the original posting"
                      aria-label={`Open ${application.title} on the portal`}
                    >
                      <ExternalLink className="h-3.5 w-3.5" />
                    </a>
                  ) : (
                    <span className="hidden sm:block" />
                  )}
                </div>
              )
            })}
          </div>
        )}

        <div className="flex items-center justify-between border-t border-border px-3 py-1.5 text-[10px] text-muted-foreground">
          <span>
            {items.length} shown
            {active ? ' · filtered' : ''}
          </span>
          <span className="inline-flex items-center gap-1 tabular-nums">
            <CalendarClock className="h-3 w-3" />
            {total} tracked
          </span>
        </div>
      </section>

      {editor ? (
        <ApplicationEditor
          key={editor === 'new' ? 'new' : editor.id}
          application={editor === 'new' ? null : editor}
          onClose={() => setEditor(null)}
        />
      ) : null}
    </div>
  )
}
