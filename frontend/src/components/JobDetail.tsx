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

import { useCheckLiveness, useCompany, useFetchJd, useJob, usePatchCompany, usePatchJob, useRefreshCompany } from '@/api/queries'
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

function CompanyPanel({
  companyId,
  companyName,
}: {
  companyId: number | null
  companyName: string | null
}) {
  const company = useCompany(companyId)
  const refresh = useRefreshCompany()
  const patch = usePatchCompany()
  const pushToast = useUiStore((state) => state.pushToast)
  if (!companyId) return null

  const data = company.data
  const confidence = data?.confidence ?? 'unknown'
  const reasons = data?.signals.reasons ?? []
  const tone: 'success' | 'warning' | 'destructive' | 'secondary' =
    confidence === 'high'
      ? 'success'
      : confidence === 'medium'
        ? 'warning'
        : confidence === 'low'
          ? 'destructive'
          : 'secondary'
  const name = companyName ?? data?.name ?? ''
  const search = encodeURIComponent(name)
  const website =
    data?.website_url ?? (data?.domain ? `https://${data.domain}` : null)
  const links = [
    website ? { label: 'Website', href: website } : null,
    {
      label: 'LinkedIn',
      href: `https://www.linkedin.com/search/results/companies/?keywords=${search}`,
    },
    {
      label: 'AmbitionBox',
      href: `https://www.ambitionbox.com/search?q=${search}`,
    },
    {
      label: 'Glassdoor',
      href: `https://www.glassdoor.co.in/Search/results.htm?keyword=${search}`,
    },
    {
      label: 'MCA',
      href: 'https://www.mca.gov.in/mcafoportal/viewCompanyMasterData.do',
    },
  ].filter(Boolean) as { label: string; href: string }[]

  const verdict = (value: 'verified' | 'blocked' | 'none') =>
    patch.mutate(
      { companyId, patch: { user_verdict: value } },
      {
        onSuccess: () =>
          pushToast(
            value === 'blocked'
              ? 'Company blocked.'
              : value === 'verified'
                ? 'Company marked verified.'
                : 'Company verdict cleared.',
            'success',
          ),
        onError: () => pushToast('Could not update the company.', 'error'),
      },
    )

  return (
    <div className="border-b border-border bg-muted/20 px-4 py-2.5">
      <div className="flex flex-wrap items-center gap-2">
        <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">
          Company check
        </p>
        <Badge variant={tone}>confidence: {confidence}</Badge>
        {data?.user_verdict !== 'none' ? (
          <Badge variant={data?.user_verdict === 'blocked' ? 'destructive' : 'success'}>
            {data?.user_verdict}
          </Badge>
        ) : null}
        {data?.job_count ? (
          <span className="text-[10px] text-muted-foreground">
            {data.job_count} listing{data.job_count === 1 ? '' : 's'} seen
          </span>
        ) : null}
        <div className="ml-auto flex gap-1">
          <Button
            variant="ghost"
            size="sm"
            onClick={() =>
              refresh.mutate(
                { companyId, checks: ['domain'] },
                {
                  onError: () =>
                    pushToast('Could not refresh company signals.', 'error'),
                },
              )
            }
            disabled={refresh.isPending}
          >
            <RefreshCw className="h-3 w-3" />
            {refresh.isPending ? 'Checking…' : 'Refresh'}
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => verdict('verified')}
            disabled={patch.isPending}
          >
            <CheckCircle2 className="h-3 w-3" />
            Verify
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => verdict('blocked')}
            disabled={patch.isPending}
          >
            <EyeOff className="h-3 w-3" />
            Block
          </Button>
        </div>
      </div>

      {reasons.length > 0 ? (
        <ul className="mt-1.5 space-y-0.5 text-[10.5px] leading-relaxed text-muted-foreground">
          {reasons.slice(0, 5).map((reason) => (
            <li key={reason}>· {reason}</li>
          ))}
        </ul>
      ) : (
        <p className="mt-1.5 text-[10.5px] text-muted-foreground">
          No signals yet. Refresh to check the company domain, or verify it
          yourself.
        </p>
      )}

      <div className="mt-1.5 flex flex-wrap gap-1">
        {links.map((link) => (
          <a
            key={link.label}
            href={link.href}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 border border-border px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground hover:bg-muted hover:text-foreground"
          >
            {link.label}
            <ExternalLink className="h-2.5 w-2.5" />
          </a>
        ))}
      </div>
      <p className="mt-1 text-[9.5px] text-muted-foreground">
        Confidence is a heuristic from public signals, not a verdict. Always
        verify before sharing personal details.
      </p>
    </div>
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
  const checkLiveness = useCheckLiveness()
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

  const handleLiveness = () => {
    checkLiveness.mutate(
      { jobId: job.id, searchId },
      {
        onSuccess: (data) =>
          pushToast(
            data.liveness_status === 'closed'
              ? 'This posting looks closed.'
              : data.liveness_status === 'open'
                ? 'Posting is still open.'
                : 'Could not verify the posting right now.',
            data.liveness_status === 'closed' ? 'error' : 'info',
          ),
        onError: () => pushToast('Could not check the posting.', 'error'),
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
              {job.liveness_status === 'closed' ? (
                <Badge variant="destructive">closed</Badge>
              ) : null}
              {job.risk_level && job.risk_level !== 'none' ? (
                <Badge
                  variant={
                    job.risk_level === 'high' ? 'destructive' : 'warning'
                  }
                >
                  risk: {job.risk_level}
                </Badge>
              ) : null}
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
          <Button
            variant="secondary"
            size="sm"
            onClick={handleLiveness}
            disabled={checkLiveness.isPending}
            title="Check whether the original posting is still open"
          >
            <RefreshCw className="h-3 w-3" />
            {checkLiveness.isPending ? 'Checking…' : 'Check status'}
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

      <CompanyPanel companyId={job.company_id} companyName={job.company} />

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

      {job.sources.length > 1 ? (
        <div className="border-b border-border bg-muted/20 px-4 py-2.5">
          <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">
            Found on {job.sources.length} portals
          </p>
          <div className="mt-1 flex flex-wrap gap-1">
            {job.sources.map((source) => (
              <a
                key={`${source.platform}-${source.canonical_url}`}
                href={source.source_url ?? source.canonical_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 border border-border px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground hover:bg-muted hover:text-foreground"
              >
                {platformStyle(source.platform).label}
                <ExternalLink className="h-2.5 w-2.5" />
              </a>
            ))}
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
