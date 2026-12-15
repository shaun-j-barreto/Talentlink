import { ArrowLeft, BriefcaseBusiness, ClipboardCheck, Lock, Search, Settings } from 'lucide-react'

import { useApplicationSummary } from '@/api/queries'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import { useUiStore } from '@/stores/ui'
import { SessionBadges } from './SessionBadges'

export function Header() {
  const view = useUiStore((state) => state.view)
  const setView = useUiStore((state) => state.setView)
  const summary = useApplicationSummary()
  const appliedCount = summary.data?.total ?? 0

  return (
    <header className="sticky top-0 z-30 border-b border-border bg-background">
      <div className="mx-auto flex h-14 max-w-[1600px] items-center gap-2 px-3 sm:gap-3 sm:px-4 lg:px-6">
        <button
          type="button"
          onClick={() => setView('dashboard')}
          className="flex items-center gap-2.5 text-left focus-visible:outline focus-visible:outline-1 focus-visible:outline-primary"
          aria-label="TalentLink dashboard"
        >
          <span className="flex h-8 w-8 items-center justify-center border border-primary bg-primary text-primary-foreground">
            <BriefcaseBusiness className="h-4 w-4" />
          </span>
          <span className="hidden leading-tight sm:block">
            <span className="block text-sm font-semibold tracking-tight text-foreground">
              TalentLink
            </span>
            <span className="hidden text-[11px] text-muted-foreground sm:block">
              Local job finder
            </span>
          </span>
        </button>

        <span className="ml-1 hidden items-center gap-1 border border-emerald-900 bg-emerald-950/50 px-2 py-0.5 text-[10px] font-medium text-emerald-300 md:inline-flex">
          <Lock className="h-2.5 w-2.5" />
          Local only
        </span>

        <nav className="ml-2 flex items-center gap-1" aria-label="Main views">
          <button
            type="button"
            onClick={() => setView('dashboard')}
            className={cn(
              'inline-flex h-8 items-center gap-1.5 border px-2.5 text-[11px] font-medium',
              view === 'dashboard'
                ? 'border-primary bg-accent text-accent-foreground'
                : 'border-transparent text-muted-foreground hover:bg-muted hover:text-foreground',
            )}
            aria-current={view === 'dashboard' ? 'page' : undefined}
          >
            <Search className="h-3 w-3" />
            Search
          </button>
          <button
            type="button"
            onClick={() => setView('applied')}
            className={cn(
              'inline-flex h-8 items-center gap-1.5 border px-2.5 text-[11px] font-medium',
              view === 'applied'
                ? 'border-primary bg-accent text-accent-foreground'
                : 'border-transparent text-muted-foreground hover:bg-muted hover:text-foreground',
            )}
            aria-current={view === 'applied' ? 'page' : undefined}
          >
            <ClipboardCheck className="h-3 w-3" />
            Applied
            {appliedCount > 0 ? (
              <span className="border border-current px-1 text-[10px] tabular-nums">
                {appliedCount}
              </span>
            ) : null}
          </button>
        </nav>

        <div className="ml-auto flex items-center gap-2">
          <SessionBadges />
          {view === 'settings' ? (
            <Button
              variant="outline"
              size="sm"
              onClick={() => setView('dashboard')}
              aria-label="Back to search"
              title="Back to search"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Back to search</span>
            </Button>
          ) : (
            <Button
              variant="outline"
              size="sm"
              onClick={() => setView('settings')}
              aria-label="Settings"
              title="Settings"
            >
              <Settings className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Settings</span>
            </Button>
          )}
        </div>
      </div>
    </header>
  )
}
