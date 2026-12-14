import { History, Loader2 } from 'lucide-react'

import { useSearches } from '@/api/queries'
import { formatDateTime, SEARCH_STATUS } from '@/lib/format'
import { cn } from '@/lib/utils'

export function SearchHistory({
  activeSearchId,
  onSelect,
}: {
  activeSearchId: string | null
  onSelect: (searchId: string) => void
}) {
  const searches = useSearches()
  const items = searches.data ?? []

  return (
    <aside className="rounded-xl border border-border bg-card shadow-sm">
      <div className="flex items-center gap-1.5 border-b border-border px-3 py-2">
        <History className="h-3 w-3 text-slate-400" />
        <h2 className="text-[11px] font-semibold text-slate-700">
          Recent searches
        </h2>
        {searches.isFetching ? (
          <Loader2 className="ml-auto h-3 w-3 animate-spin text-slate-300" />
        ) : null}
      </div>

      {searches.isLoading ? (
        <div className="space-y-2 p-3">
          {Array.from({ length: 4 }).map((_, index) => (
            <div key={index} className="space-y-1.5">
              <div className="skeleton h-2.5 w-3/4 rounded" />
              <div className="skeleton h-2 w-1/2 rounded" />
            </div>
          ))}
        </div>
      ) : items.length === 0 ? (
        <p className="px-3 py-4 text-[10.5px] leading-relaxed text-muted-foreground">
          Your searches will appear here. They stay on this machine.
        </p>
      ) : (
        <ul className="max-h-[46vh] overflow-y-auto scrollbar-thin">
          {items.map((search) => {
            const badge = SEARCH_STATUS[search.status]
            const active = search.id === activeSearchId
            return (
              <li key={search.id}>
                <button
                  type="button"
                  onClick={() => onSelect(search.id)}
                  title={`${search.params.keywords.join(', ')} · ${formatDateTime(search.created_at)}`}
                  className={cn(
                    'w-full border-b border-border/60 px-3 py-2 text-left transition last:border-b-0',
                    active ? 'bg-indigo-50/80' : 'hover:bg-muted/60',
                  )}
                >
                  <div className="flex items-center gap-1.5">
                    <span
                      className={cn('h-1.5 w-1.5 shrink-0 rounded-full', badge.dot)}
                    />
                    <span className="truncate text-[11px] font-medium text-slate-700">
                      {search.params.keywords.join(', ')}
                    </span>
                  </div>
                  <div className="mt-0.5 flex items-center justify-between gap-1 pl-3 text-[9.5px] text-slate-400">
                    <span className="truncate">
                      {search.params.location ?? 'Anywhere'} ·{' '}
                      {formatDateTime(search.created_at)}
                    </span>
                    <span className="shrink-0 tabular-nums">
                      {search.result_count}
                    </span>
                  </div>
                </button>
              </li>
            )
          })}
        </ul>
      )}
    </aside>
  )
}
