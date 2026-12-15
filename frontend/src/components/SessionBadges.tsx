import { useSessions, useStartLogin } from '@/api/queries'
import { cn } from '@/lib/utils'
import { useUiStore } from '@/stores/ui'

export function SessionBadges() {
  const sessions = useSessions()
  const startLogin = useStartLogin()
  const pushToast = useUiStore((state) => state.pushToast)

  const items = (sessions.data ?? []).filter((item) => item.requires_login)
  if (sessions.isLoading || items.length === 0) return null

  return (
    <div
      className="hidden items-center gap-1 md:flex"
      aria-label="Portal login status"
    >
      {items.slice(0, 6).map((item) => {
        const running = item.login_state === 'running'
        const saved = item.status === 'saved'
        return (
          <button
            key={item.platform}
            type="button"
            disabled={running || startLogin.isPending}
            title={
              running
                ? item.login_message ?? 'Waiting for you to sign in.'
                : saved
                  ? `${item.label}: session saved`
                  : `${item.label}: click to sign in manually`
            }
            onClick={() => {
              if (running) {
                pushToast(
                  item.login_message ?? 'Waiting for you to sign in.',
                  'info',
                )
                return
              }
              if (saved) {
                pushToast(
                  `${item.label} already has a saved session. Manage it in Settings → Portal sessions.`,
                  'info',
                )
                return
              }
              startLogin.mutate(
                { platform: item.platform },
                {
                  onSuccess: (result) => {
                    pushToast(
                      result.message ??
                        `Sign in to ${item.label} in the Firefox window.`,
                      result.status === 'failed' ? 'error' : 'info',
                    )
                  },
                  onError: () =>
                    pushToast(
                      `Could not start the ${item.label} login.`,
                      'error',
                    ),
                },
              )
            }}
            className="inline-flex items-center gap-1.5 border border-border bg-transparent px-2 py-1 text-[10px] font-medium text-muted-foreground hover:border-border-strong hover:text-foreground disabled:cursor-wait disabled:opacity-70"
          >
            <span
              className={cn(
                'h-1.5 w-1.5',
                running
                  ? 'bg-amber-400'
                  : saved
                    ? 'bg-emerald-400'
                    : 'bg-border-strong',
              )}
            />
            {item.label}
            {running ? (
              <span className="text-amber-300">· waiting</span>
            ) : null}
          </button>
        )
      })}
    </div>
  )
}
