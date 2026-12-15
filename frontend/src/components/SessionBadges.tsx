import { useSessions } from '@/api/queries'
import { cn } from '@/lib/utils'
import { useUiStore } from '@/stores/ui'

export function SessionBadges() {
  const sessions = useSessions()
  const pushToast = useUiStore((state) => state.pushToast)

  const items = (sessions.data ?? []).filter((item) => item.requires_login)
  if (sessions.isLoading || items.length === 0) return null

  return (
    <div
      className="hidden items-center gap-1 md:flex"
      aria-label="Portal login status"
    >
      {items.slice(0, 6).map((item) => (
        <button
          key={item.platform}
          type="button"
          title={
            item.status === 'saved'
              ? `${item.label}: session saved`
              : `${item.label}: no saved session`
          }
          onClick={() =>
            pushToast(
              item.status === 'saved'
                ? `${item.label} has a saved session. Login management arrives with the LinkedIn adapter (M4).`
                : `${item.label} needs a manual login. The headed login flow arrives with the LinkedIn adapter (M4).`,
              'info',
            )
          }
          className="inline-flex items-center gap-1.5 border border-border bg-transparent px-2 py-1 text-[10px] font-medium text-muted-foreground hover:border-border-strong hover:text-foreground"
        >
          <span
            className={cn(
              'h-1.5 w-1.5',
              item.status === 'saved' ? 'bg-emerald-400' : 'bg-amber-400',
            )}
          />
          {item.label}
        </button>
      ))}
    </div>
  )
}
