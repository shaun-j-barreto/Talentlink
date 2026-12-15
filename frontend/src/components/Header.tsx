import { ArrowLeft, BriefcaseBusiness, Lock, Settings } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { useUiStore } from '@/stores/ui'
import { SessionBadges } from './SessionBadges'

export function Header() {
  const view = useUiStore((state) => state.view)
  const setView = useUiStore((state) => state.setView)

  return (
    <header className="sticky top-0 z-30 border-b border-border bg-background">
      <div className="mx-auto flex h-14 max-w-[1600px] items-center gap-3 px-4 lg:px-6">
        <button
          type="button"
          onClick={() => setView('dashboard')}
          className="flex items-center gap-2.5 text-left focus-visible:outline focus-visible:outline-1 focus-visible:outline-primary"
          aria-label="TalentLink dashboard"
        >
          <span className="flex h-8 w-8 items-center justify-center border border-primary bg-primary text-primary-foreground">
            <BriefcaseBusiness className="h-4 w-4" />
          </span>
          <span className="leading-tight">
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
