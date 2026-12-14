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
  return job.salary?.trim() || 'Salary not listed'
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
    className: 'bg-slate-100 text-slate-600 border-slate-200',
    dot: 'bg-slate-400',
  },
  running: {
    label: 'Running',
    className: 'bg-indigo-50 text-indigo-700 border-indigo-200',
    dot: 'bg-indigo-500 animate-pulse',
  },
  done: {
    label: 'Done',
    className: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    dot: 'bg-emerald-500',
  },
  partial: {
    label: 'Partial',
    className: 'bg-amber-50 text-amber-700 border-amber-200',
    dot: 'bg-amber-500',
  },
  failed: {
    label: 'Failed',
    className: 'bg-rose-50 text-rose-700 border-rose-200',
    dot: 'bg-rose-500',
  },
  cancelled: {
    label: 'Cancelled',
    className: 'bg-slate-100 text-slate-600 border-slate-200',
    dot: 'bg-slate-400',
  },
}

export const JOB_STATUS: Record<
  JobStatus,
  { label: string; className: string }
> = {
  new: { label: 'New', className: 'text-slate-500' },
  saved: { label: 'Saved', className: 'text-amber-700' },
  applied: { label: 'Applied', className: 'text-emerald-700' },
  hidden: { label: 'Hidden', className: 'text-slate-400' },
  rejected: { label: 'Rejected', className: 'text-rose-600' },
}

export function applyTypeLabel(applyType: string | null): string {
  if (applyType === 'easy') return 'Easy apply'
  if (applyType === 'external') return 'Company site'
  return 'On portal'
}

export function scoreTone(score: number | null): string {
  if (score === null) return 'bg-slate-100 text-slate-500 border-slate-200'
  if (score >= 0.75) return 'bg-emerald-50 text-emerald-700 border-emerald-200'
  if (score >= 0.5) return 'bg-indigo-50 text-indigo-700 border-indigo-200'
  return 'bg-slate-50 text-slate-600 border-slate-200'
}

export function formatCount(count: number, noun: string): string {
  return `${count} ${noun}${count === 1 ? '' : 's'}`
}
