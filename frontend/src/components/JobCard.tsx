import { ExternalLink, MapPin, Wallet } from 'lucide-react'

import type { JobSummary } from '@/api/types'
import { Badge } from '@/components/ui/badge'
import {
  applyTypeLabel,
  companyInitial,
  experienceLabel,
  formatPosted,
  formatScore,
  JOB_STATUS,
  locationLabel,
  salaryLabel,
  scoreTone,
} from '@/lib/format'
import { platformStyle } from '@/lib/platforms'
import { cn } from '@/lib/utils'

export function JobCard({
  job,
  selected,
  onSelect,
}: {
  job: JobSummary
  selected: boolean
  onSelect: (job: JobSummary) => void
}) {
  const platform = platformStyle(job.platform)
  const reasons = job.matched_on?.reasons ?? []
  const status = JOB_STATUS[job.status]
  const experience = experienceLabel(job)

  return (
    <div
      role="button"
      tabIndex={0}
      aria-pressed={selected}
      onClick={() => onSelect(job)}
      onKeyDown={(event) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault()
          onSelect(job)
        }
      }}
      className={cn(
        'group relative cursor-pointer border-b border-border px-3 py-3 last:border-b-0 focus-visible:outline focus-visible:outline-1 focus-visible:outline-primary',
        selected
          ? 'border-l-2 border-l-primary bg-surface-raised'
          : 'bg-transparent hover:bg-muted/60',
      )}
    >
      <div className="flex items-start gap-2.5">
        <span
          className={cn(
            'mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center border text-xs font-semibold',
            platform.badge,
          )}
          aria-hidden
        >
          {companyInitial(job.company)}
        </span>

        <div className="min-w-0 flex-1">
          <div className="flex items-start gap-2">
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-1.5">
                {job.is_new ? (
                  <span
                    className="h-1.5 w-1.5 shrink-0 bg-primary"
                    title="First seen in this search"
                  />
                ) : null}
                <h3 className="truncate text-[13px] font-semibold leading-5 text-foreground">
                  {job.title}
                </h3>
              </div>
              <p className="mt-0.5 truncate text-[11px] text-muted-foreground">
                <span className="font-medium text-foreground/90">
                  {job.company ?? 'Company not listed'}
                </span>
                {job.employment_type ? (
                  <span> · {job.employment_type}</span>
                ) : null}
                {experience ? (
                  <span> · {experience}</span>
                ) : null}
              </p>
            </div>

            <div className="flex shrink-0 flex-col items-end gap-1">
              <span
                className={cn(
                  'border px-1.5 py-0.5 text-[10px] font-semibold tabular-nums',
                  scoreTone(job.match_score),
                )}
                title="Match score"
              >
                {formatScore(job.match_score)}
              </span>
              <span className="text-[10px] text-muted-foreground">
                {formatPosted(job.posted_at, job.posted_text)}
              </span>
            </div>
          </div>

          <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[10.5px] text-muted-foreground">
            <span className="inline-flex min-w-0 items-center gap-1">
              <MapPin className="h-3 w-3 shrink-0" />
              <span className="truncate">{locationLabel(job)}</span>
            </span>
            <span className="inline-flex items-center gap-1">
              <Wallet className="h-3 w-3 shrink-0" />
              <span className="truncate">{salaryLabel(job)}</span>
            </span>
            <span className={cn('font-medium', status.className)}>
              {status.label}
            </span>
          </div>

          <div className="mt-1.5 flex flex-wrap items-center gap-1">
            <Badge className={cn('border', platform.badge)}>
              <span className={cn('h-1.5 w-1.5', platform.dot)} />
              {platform.label}
            </Badge>
            <Badge variant="outline">{applyTypeLabel(job.apply_type)}</Badge>
            {job.source_platforms.length > 1 ? (
              <Badge variant="accent">
                on {job.source_platforms.length} portals
              </Badge>
            ) : null}
            {job.risk_flags.includes('agency') ? (
              <Badge variant="warning">agency</Badge>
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
            {job.liveness_status === 'closed' ? (
              <Badge variant="secondary">closed</Badge>
            ) : null}
            {reasons.slice(0, 2).map((reason) => (
              <Badge key={reason} variant="secondary" className="font-normal">
                {reason}
              </Badge>
            ))}
            <a
              href={job.canonical_url}
              target="_blank"
              rel="noopener noreferrer"
              onClick={(event) => event.stopPropagation()}
              className="ml-auto inline-flex items-center gap-0.5 px-1 py-0.5 text-[10px] font-medium text-muted-foreground hover:text-primary"
              title="Open the original posting"
            >
              <ExternalLink className="h-3 w-3" />
            </a>
          </div>
        </div>
      </div>
    </div>
  )
}
