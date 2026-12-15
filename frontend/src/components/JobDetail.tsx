import { useMemo, useState } from 'react'
import DOMPurify from 'dompurify'
import {
  Bookmark,
  BookmarkCheck,
  BriefcaseBusiness,
  CheckCircle2,
  ExternalLink,
  EyeOff,
  Loader2,
  RefreshCw,
  X,
} from 'lucide-react'

import { useFetchJd, useJob, usePatchJob } from '@/api/queries'
import type { JobDetail as JobDetailModel, JobStatus } from '@/api/types'
import { ApiError } from '@/api/client'
import { Badge } from '@/components/ui/badge'
import { Button, buttonVariants } from '@/components/ui/button'
import { EmptyState, Separator, Spinner } from '@/components/ui/feedback'
import { Textarea } from '@/components/ui/input'
import {
  applyTypeLabel,
  experienceLabel,
  formatDateTime,
  formatPosted,
  formatScore,
  JOB_STATUS,
  locationLabel,
  salaryLabel,
  scoreTone,
} from '@/lib/format'
import { platformStyle } from '@/lib/platforms'
import { cn } from '@/lib/utils'
import { useUiStore } from '@/stores/ui'

let hooksInstalled = false

function installLinkHooks() {
  if (hooksInstalled) return
  hooksInstalled = true
  DOMPurify.addHook('afterSanitizeAttributes', (node) => {
    if (node.tagName === 'A') {
      node.setAttribute('target', '_blank')
      node.setAttribute('rel', 'noopener noreferrer')
    }
  })
}

function sanitize(html: string): string {
  installLinkHooks()
  return DOMPurify.sanitize(html, {
    USE_PROFILES: { html: true },
    FORBID_TAGS: ['style', 'form', 'input', 'button'],
    FORBID_ATTR: ['style'],
  })
}

function ScoreRing({ score }: { score: number | null }) {
  return (
    <span
      className={cn(
        'flex h-10 w-10 shrink-0 flex-col items-center justify-center border text-[9px] font-medium leading-none',
        scoreTone(score),
      )}
      title="Match score"
    >
      <span className="text-sm font-semibold tabular-nums">
        {formatScore(score)}
      </span>
      match
    </span>
  )
}

function DetailBody({
  job,
  searchId,
}: {
  job: JobDetailModel
  searchId: string | null
}) {
  const pushToast = useUiStore((state) => state.pushToast)
  const setView = useUiStore((state) => state.setView)
  const patch = usePatchJob()
  const fetchJd = useFetchJd()
  const [notes, setNotes] = useState(job.notes ?? '')
  const [notesDirty, setNotesDirty] = useState(false)

  const html = useMemo(() => {
    if (job.description_html) return sanitize(job.description_html)
    return null
  }, [job.description_html])

  const setStatus = (status: JobStatus) => {
    patch.mutate(
      { jobId: job.id, patch: { status } },
      {
        onSuccess: () =>
          pushToast(
            status === 'saved'
              ? 'Saved to your list.'
              : status === 'applied'
                ? 'Marked as applied and added to your tracker.'
                : status === 'hidden'
                  ? 'Hidden from the current list.'
                  : status === 'new'
                    ? 'Moved back to new.'
                    : 'Marked as rejected.',
            'success',
          ),
        onError: (error) =>
          pushToast(
            error instanceof ApiError ? error.message : 'Could not update the job.',
            'error',
          ),
      },
    )
  }

  const handleFetch = () => {
    fetchJd.mutate(
      { jobId: job.id, searchId },
      {
        onError: (error) =>
          pushToast(
            error instanceof ApiError
              ? error.message
              : 'Could not fetch the description.',
            'error',
          ),
      },
    )
  }

  const saveNotes = () => {
    patch.mutate(
      { jobId: job.id, patch: { notes } },
      {
        onSuccess: () => {
          setNotesDirty(false)
          pushToast('Note saved.', 'success')
        },
        onError: () => pushToast('Could not save the note.', 'error'),
      },
    )
  }

  const matched = job.matched_on
  const status = JOB_STATUS[job.status]
  const platform = platformStyle(job.platform)

  return (
    <>
      <div className="border-b border-border p-4">
        <div className="flex items-start gap-3">
          <ScoreRing score={job.match_score} />
          <div className="min-w-0 flex-1">
            <h2 className="text-sm font-semibold leading-5 text-foreground">
              {job.title}
            </h2>
            <p className="mt-0.5 text-xs text-muted-foreground">
              {job.company ?? 'Company not listed'}
            </p>
            <div className="mt-1.5 flex flex-wrap items-center gap-1">
              <Badge className={cn('border', platform.badge)}>
                <span className={cn('h-1.5 w-1.5', platform.dot)} />
                {platform.label}
              </Badge>
              <Badge variant="outline">{applyTypeLabel(job.apply_type)}</Badge>
              <Badge variant="outline">{locationLabel(job)}</Badge>
              <span className={cn('text-[10px] font-medium', status.className)}>
                {status.label}
              </span>
            </div>
          </div>
        </div>

        <dl className="mt-3 grid grid-cols-2 gap-x-3 gap-y-1.5 text-[10.5px]">
          <div>
            <dt className="text-muted-foreground">Posted</dt>
            <dd className="text-foreground">
              {formatPosted(job.posted_at, job.posted_text)}
              {job.posted_confidence === 'unknown' ? ' (unknown)' : ''}
            </dd>
          </div>
          <div>
            <dt className="text-muted-foreground">Salary</dt>
            <dd className="text-foreground">
              {salaryLabel(job)}
              {job.salary_source === 'jd' ? (
                <span className="text-muted-foreground"> · from JD</span>
              ) : null}
            </dd>
          </div>
          <div>
            <dt className="text-muted-foreground">Experience</dt>
            <dd className="text-foreground">
              {experienceLabel(job) ?? 'Not listed'}
              {job.experience_source === 'jd' ? (
                <span className="text-muted-foreground"> · from JD</span>
              ) : null}
            </dd>
          </div>
          <div>
            <dt className="text-muted-foreground">First seen</dt>
            <dd className="text-foreground">{formatDateTime(job.first_seen_at)}</dd>
          </div>
        </dl>

        <div className="mt-3 flex flex-wrap gap-1.5">
          <Button
            variant={job.status === 'saved' ? 'default' : 'secondary'}
            size="sm"
            onClick={() => setStatus(job.status === 'saved' ? 'new' : 'saved')}
            disabled={patch.isPending}
          >
            {job.status === 'saved' ? (
              <BookmarkCheck className="h-3 w-3" />
            ) : (
              <Bookmark className="h-3 w-3" />
            )}
            {job.status === 'saved' ? 'Saved' : 'Save'}
          </Button>
          <Button
            variant={job.application_id ? 'default' : 'secondary'}
            size="sm"
            onClick={() => {
              if (job.application_id) {
                setView('applied')
              } else {
                setStatus('applied')
              }
            }}
            disabled={patch.isPending}
            title={
              job.application_id
                ? 'Open the applied tracker'
                : 'Mark the job applied and add it to the tracker'
            }
          >
            <CheckCircle2 className="h-3 w-3" />
            {job.application_id ? 'Tracked' : 'Applied'}
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setStatus('hidden')}
            disabled={patch.isPending}
          >
            <EyeOff className="h-3 w-3" />
            Hide
          </Button>
          <a
            href={job.canonical_url}
            target="_blank"
            rel="noopener noreferrer"
            title={job.canonical_url}
            className={buttonVariants({
              variant: 'ghost',
              size: 'sm',
              className: 'ml-auto',
            })}
          >
            Open on portal
            <ExternalLink className="h-3 w-3" />
          </a>
        </div>
      </div>

      {matched ? (
        <div className="border-b border-border bg-muted/40 px-4 py-2.5">
          <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">
            Why it matched
          </p>
          <div className="mt-1 flex flex-wrap gap-1">
            {(matched.keywords ?? []).map((item) => (
              <Badge key={`k-${item}`} variant="accent">
                keyword: {item}
              </Badge>
            ))}
            {(matched.skills ?? []).map((item) => (
              <Badge key={`s-${item}`} variant="secondary">
                skill: {item}
              </Badge>
            ))}
            {(matched.title ?? []).map((item) => (
              <Badge key={`t-${item}`} variant="outline">
                title: {item}
              </Badge>
            ))}
            {matched.location ? (
              <Badge variant="outline">location: {matched.location}</Badge>
            ) : null}
            {matched.fresh ? <Badge variant="success">fresh</Badge> : null}
            {matched.recency ? (
              <Badge variant="outline">{matched.recency}</Badge>
            ) : null}
          </div>
        </div>
      ) : null}

      <div className="min-h-0 flex-1 overflow-y-auto scrollbar-thin px-4 py-3">
        <div className="mb-2 flex items-center justify-between gap-2">
          <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">
            Job description
          </p>
          {!job.description && job.jd_status !== 'pending' ? (
            <Button
              variant="ghost"
              size="sm"
              onClick={handleFetch}
              disabled={fetchJd.isPending}
            >
              {fetchJd.isPending ? (
                <Loader2 className="h-3 w-3" />
              ) : (
                <RefreshCw className="h-3 w-3" />
              )}
              Fetch
            </Button>
          ) : null}
        </div>

        {job.jd_status === 'pending' ? (
          <div className="flex items-center gap-2 border border-dashed border-border px-3 py-4 text-xs text-muted-foreground">
            <Spinner />
            Description is being fetched…
          </div>
        ) : html ? (
          <div
            className="jd-content"
            // Sanitized with DOMPurify above; links are forced to
            // target=_blank with rel=noopener noreferrer.
            dangerouslySetInnerHTML={{ __html: html }}
          />
        ) : job.description ? (
          <p className="jd-content whitespace-pre-wrap">{job.description}</p>
        ) : (
          <div className="border border-dashed border-border px-3 py-6 text-center">
            <BriefcaseBusiness className="mx-auto mb-1.5 h-4 w-4 text-muted-foreground" />
            <p className="text-[11px] text-muted-foreground">
              The portal did not include a description in the listing. Open the
              posting to read it in full.
            </p>
            <Button
              variant="outline"
              size="sm"
              className="mt-2"
              onClick={handleFetch}
              disabled={fetchJd.isPending}
            >
              {fetchJd.isPending ? (
                <Loader2 className="h-3 w-3" />
              ) : (
                <RefreshCw className="h-3 w-3" />
              )}
              Try fetching again
            </Button>
          </div>
        )}
      </div>

      <div className="border-t border-border p-3">
        <label
          htmlFor="job-notes"
          className="mb-1 block text-[10px] font-semibold uppercase tracking-wide text-muted-foreground"
        >
          Private note
        </label>
        <Textarea
          id="job-notes"
          value={notes}
          onChange={(event) => {
            setNotes(event.target.value)
            setNotesDirty(true)
          }}
          placeholder="Why you like it, who referred you, follow-up date…"
          className="min-h-16 text-xs"
        />
        <div className="mt-2 flex items-center justify-end gap-2">
          <Button
            variant="secondary"
            size="sm"
            disabled={!notesDirty || patch.isPending}
            onClick={saveNotes}
          >
            {patch.isPending ? <Loader2 className="h-3 w-3" /> : null}
            Save note
          </Button>
        </div>
        <Separator className="mt-2" />
        <p className="mt-1.5 truncate text-[9.5px] text-muted-foreground" title={job.canonical_url}>
          {job.canonical_url}
        </p>
      </div>
    </>
  )
}

export function JobDetail({
  jobId,
  searchId,
  onClose,
}: {
  jobId: number | null
  searchId: string | null
  onClose?: () => void
}) {
  const job = useJob(jobId, searchId)

  return (
    <div className="flex h-full min-h-0 flex-col overflow-hidden border border-border bg-card">
      <div className="flex items-center justify-between border-b border-border px-4 py-2">
        <span className="text-[11px] font-semibold text-foreground">
          Job details
        </span>
        {onClose ? (
          <button
            type="button"
            onClick={onClose}
            className="p-1 text-muted-foreground hover:bg-muted hover:text-foreground lg:hidden"
            aria-label="Close details"
          >
            <X className="h-4 w-4" />
          </button>
        ) : null}
      </div>

      {jobId === null ? (
        <div className="flex flex-1 items-center justify-center">
          <EmptyState
            icon={<BriefcaseBusiness className="h-5 w-5" />}
            title="Select a job"
            description="Pick a result to read the full description, save it, or track your status. TalentLink never submits applications."
          />
        </div>
      ) : job.isLoading ? (
        <div className="space-y-3 p-4">
          <div className="skeleton h-5 w-2/3" />
          <div className="skeleton h-3 w-1/2" />
          <div className="skeleton h-20 w-full" />
          <div className="skeleton h-3 w-full" />
          <div className="skeleton h-3 w-5/6" />
        </div>
      ) : job.isError ? (
        <div className="flex flex-1 items-center justify-center p-4 text-center">
          <div>
            <p className="text-xs font-medium text-rose-300">
              Could not load this job.
            </p>
            <Button
              variant="outline"
              size="sm"
              className="mt-2"
              onClick={() => job.refetch()}
            >
              Retry
            </Button>
          </div>
        </div>
      ) : job.data ? (
        <DetailBody key={job.data.id} job={job.data} searchId={searchId} />
      ) : null}
    </div>
  )
}
