import { ArrowLeft, BriefcaseBusiness, Lock, Settings } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { useUiStore } from '@/stores/ui'
import { SessionBadges } from './SessionBadges'

export function Header() {
  const view = useUiStore((state) => state.view)
  const setView = useUiStore((state) => state.setView)

  return (
    <header className="sticky top-0 z-30 border-b border-border/80 bg-white/85 backdrop-blur">
      <div className="mx-auto flex h-14 max-w-[1600px] items-center gap-3 px-4 lg:px-6">
        <button
          type="button"
          onClick={() => setView('dashboard')}
          className="group flex items-center gap-2.5 rounded-lg text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-200"
          aria-label="TalentLink dashboard"
        >
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-600 to-sky-500 text-white shadow-sm">
            <BriefcaseBusiness className="h-4 w-4" />
          </span>
          <span className="leading-tight">
            <span className="block text-sm font-semibold tracking-tight text-slate-900">
              TalentLink
            </span>
            <span className="hidden text-[11px] text-muted-foreground sm:block">
              Local job finder
            </span>
          </span>
        </button>

        <span className="ml-1 hidden items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[10px] font-medium text-emerald-700 md:inline-flex">
          <Lock className="h-2.5 w-2.5" />
          Local only
        </span>

        <div className="ml-auto flex items-center gap-2">
          <SessionBadges />
          {view === 'settings' ? (
            <Button
              variant="outline"
              size="sm"
              onClick={() => setView('dashboard')}
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to search
            </Button>
          ) : (
            <Button
              variant="outline"
              size="sm"
              onClick={() => setView('settings')}
            >
              <Settings className="h-3.5 w-3.5" />
              Settings
            </Button>
          )}
        </div>
      </div>
    </header>
  )
}
