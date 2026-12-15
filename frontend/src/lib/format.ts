import type { JobStatus, JobSummary, Recency, SearchStatus } from '@/api/types'

const DAY_MS = 86_400_000

export function formatPosted(
  postedAt: string | null,
  postedText?: string | null,
): string {
  if (!postedAt) {
    return postedText?.trim() || 'date unknown'
  }
  const date = new Date(postedAt)
  if (Number.isNaN(date.getTime())) {
    return postedText?.trim() || 'date unknown'
  }
  const now = new Date()
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  const postedDay = new Date(
    date.getFullYear(),
    date.getMonth(),
    date.getDate(),
  )
  const days = Math.round((today.getTime() - postedDay.getTime()) / DAY_MS)

  if (days <= 0) return 'today'
  if (days === 1) return '1d ago'
  if (days < 7) return `${days}d ago`
  if (days < 30) return `${Math.floor(days / 7)}w ago`

  return date.toLocaleDateString('en-IN', {
    day: 'numeric',
    month: 'short',
    ...(date.getFullYear() !== now.getFullYear()
      ? { year: 'numeric' as const }
      : {}),
  })
}

export function formatDate(iso: string | null): string {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleDateString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

export function formatDateTime(iso: string | null): string {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleString('en-IN', {
    day: 'numeric',
    month: 'short',
    hour: 'numeric',
    minute: '2-digit',
  })
}

export function formatRecency(recency: Recency): string {
  switch (recency.type) {
    case 'today':
      return 'Today'
    case 'hours':
      return `Last ${recency.value} hour${recency.value === 1 ? '' : 's'}`
    case 'days':
      return `Last ${recency.value} day${recency.value === 1 ? '' : 's'}`
    case 'custom':
      return `${formatDateInput(recency.from)} – ${formatDateInput(recency.to)}`
  }
}

export function formatDateInput(value: string): string {
  const date = new Date(`${value}T00:00:00`)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleDateString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

export function formatScore(score: number | null): string {
  if (score === null || Number.isNaN(score)) return '—'
  return score.toFixed(2)
}

export function companyInitial(company: string | null): string {
  if (!company) return '?'
  return company.trim().charAt(0).toUpperCase() || '?'
}

export function salaryLabel(job: JobSummary): string {
  const text = job.salary?.trim()
  if (text) return text
  const min = job.salary_min_lpa
  const max = job.salary_max_lpa
  if (min != null && max != null && max !== min) {
    return `₹${formatLpa(min)}–${formatLpa(max)} LPA`
  }
  if (min != null) {
    return max == null
      ? `₹${formatLpa(min)} LPA+`
      : `₹${formatLpa(min)} LPA`
  }
  if (max != null) return `Up to ₹${formatLpa(max)} LPA`
  return 'Salary not listed'
}

export function experienceLabel(job: JobSummary): string | null {
  const text = job.experience_text?.trim()
  if (text) return text
  const min = job.experience_min
  const max = job.experience_max
  if (min != null && max != null) {
    return min === max ? `${min} yrs` : `${min}–${max} yrs`
  }
  if (min != null) return `${min}+ yrs`
  if (max != null) return `Up to ${max} yrs`
  return null
}

function formatLpa(value: number): string {
  return Number.isInteger(value) ? String(value) : value.toFixed(1)
}

export function locationLabel(job: JobSummary): string {
  const place = job.location?.trim()
  if (place && job.remote === 1 && !/remote/i.test(place)) {
    return `${place} · Remote`
  }
  return place || (job.remote === 1 ? 'Remote' : 'Location not listed')
}

export const SEARCH_STATUS: Record<
  SearchStatus,
  { label: string; className: string; dot: string }
> = {
  queued: {
    label: 'Queued',
    className: 'bg-muted text-muted-foreground border-border',
    dot: 'bg-border-strong',
  },
  running: {
    label: 'Running',
    className: 'bg-sky-950/50 text-sky-300 border-sky-900',
    dot: 'bg-sky-400',
  },
  done: {
    label: 'Done',
    className: 'bg-emerald-950/50 text-emerald-300 border-emerald-900',
    dot: 'bg-emerald-400',
  },
  partial: {
    label: 'Partial',
    className: 'bg-amber-950/50 text-amber-300 border-amber-900',
    dot: 'bg-amber-400',
  },
  failed: {
    label: 'Failed',
    className: 'bg-rose-950/50 text-rose-300 border-rose-900',
    dot: 'bg-rose-400',
  },
  cancelled: {
    label: 'Cancelled',
    className: 'bg-muted text-muted-foreground border-border',
    dot: 'bg-border-strong',
  },
}

export const JOB_STATUS: Record<
  JobStatus,
  { label: string; className: string }
> = {
  new: { label: 'New', className: 'text-muted-foreground' },
  saved: { label: 'Saved', className: 'text-amber-300' },
  applied: { label: 'Applied', className: 'text-emerald-300' },
  hidden: { label: 'Hidden', className: 'text-muted-foreground' },
  rejected: { label: 'Rejected', className: 'text-rose-300' },
}

export function applyTypeLabel(applyType: string | null): string {
  if (applyType === 'easy') return 'Easy apply'
  if (applyType === 'external') return 'Company site'
  return 'On portal'
}

export function scoreTone(score: number | null): string {
  if (score === null) return 'bg-muted text-muted-foreground border-border'
  if (score >= 0.75) return 'bg-emerald-950/50 text-emerald-300 border-emerald-900'
  if (score >= 0.5) return 'bg-sky-950/50 text-sky-300 border-sky-900'
  return 'bg-muted text-muted-foreground border-border'
}

export function formatCount(count: number, noun: string): string {
  return `${count} ${noun}${count === 1 ? '' : 's'}`
}
