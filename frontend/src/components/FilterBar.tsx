import { ArrowDownUp, Filter, Search, X } from 'lucide-react'

import type { JobStatus, SortOrder } from '@/api/types'
import { Input, Select } from '@/components/ui/input'
import { platformStyle } from '@/lib/platforms'
import { cn } from '@/lib/utils'

const STATUS_OPTIONS: { value: JobStatus | ''; label: string }[] = [
  { value: '', label: 'All statuses' },
  { value: 'new', label: 'New' },
  { value: 'saved', label: 'Saved' },
  { value: 'applied', label: 'Applied' },
  { value: 'hidden', label: 'Hidden' },
  { value: 'rejected', label: 'Rejected' },
]

const SORT_OPTIONS: { value: SortOrder; label: string }[] = [
  { value: 'newest', label: 'Newest first' },
  { value: 'relevance', label: 'Best match' },
  { value: 'company', label: 'Company A–Z' },
]

export function FilterBar({
  total,
  sort,
  onSort,
  platform,
  onPlatform,
  platforms,
  status,
  onStatus,
  q,
  onQ,
}: {
  total: number
  sort: SortOrder
  onSort: (sort: SortOrder) => void
  platform: string
  onPlatform: (platform: string) => void
  platforms: string[]
  status: JobStatus | ''
  onStatus: (status: JobStatus | '') => void
  q: string
  onQ: (q: string) => void
}) {
  const filtered = platform !== '' || status !== '' || q !== ''
  return (
    <div className="flex flex-wrap items-center gap-2 border-b border-border px-3 py-2">
      <span className="flex items-center gap-1.5 text-[11px] font-medium text-slate-600">
        <Filter className="h-3 w-3 text-slate-400" />
        <span className="tabular-nums">{total}</span> results
      </span>

      <div className="relative ml-auto w-full sm:w-48">
        <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3 w-3 -translate-y-1/2 text-slate-400" />
        <Input
          value={q}
          onChange={(event) => onQ(event.target.value)}
          placeholder="Filter results…"
          className="h-8 pl-7 pr-7 text-xs"
          aria-label="Filter results"
        />
        {q ? (
          <button
            type="button"
            onClick={() => onQ('')}
            className="absolute right-1.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-slate-400 hover:text-slate-700"
            aria-label="Clear filter"
          >
            <X className="h-3 w-3" />
          </button>
        ) : null}
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <Select
          aria-label="Filter by portal"
          className="h-8 w-auto min-w-28 text-xs"
          value={platform}
          onChange={(event) => onPlatform(event.target.value)}
        >
          <option value="">All portals</option>
          {platforms.map((item) => (
            <option key={item} value={item}>
              {platformStyle(item).label}
            </option>
          ))}
        </Select>

        <Select
          aria-label="Filter by status"
          className={cn(
            'h-8 w-auto min-w-28 text-xs',
            status !== '' && 'border-indigo-300 text-indigo-700',
          )}
          value={status}
          onChange={(event) => onStatus(event.target.value as JobStatus | '')}
        >
          {STATUS_OPTIONS.map((item) => (
            <option key={item.value} value={item.value}>
              {item.label}
            </option>
          ))}
        </Select>

        <div className="flex items-center gap-1">
          <ArrowDownUp className="h-3 w-3 text-slate-400" />
          <Select
            aria-label="Sort results"
            className="h-8 w-auto min-w-32 text-xs"
            value={sort}
            onChange={(event) => onSort(event.target.value as SortOrder)}
          >
            {SORT_OPTIONS.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </Select>
        </div>

        {filtered ? (
          <button
            type="button"
            onClick={() => {
              onPlatform('')
              onStatus('')
              onQ('')
            }}
            className="rounded px-1.5 py-1 text-[10px] font-medium text-indigo-600 hover:bg-indigo-50"
          >
            Reset
          </button>
        ) : null}
      </div>
    </div>
  )
}
