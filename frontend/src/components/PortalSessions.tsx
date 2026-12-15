import { useState } from 'react'
import { FileDown, RefreshCw, ShieldCheck } from 'lucide-react'

import {
  useClearSession,
  useSaveSession,
  useSessions,
  useStartLogin,
} from '@/api/queries'
import type { SessionInfo } from '@/api/types'
import { Button } from '@/components/ui/button'
import { formatDate } from '@/lib/format'
import { cn } from '@/lib/utils'
import { useUiStore } from '@/stores/ui'
import { ImportSessionDialog } from './ImportSessionDialog'

type Tone = 'logged_in' | 'saved' | 'running' | 'expired' | 'failed' | 'missing'

const DOT: Record<Tone, string> = {
  logged_in: 'bg-emerald-400',
  saved: 'bg-sky-400',
  running: 'bg-amber-400',
  expired: 'bg-rose-400',
  failed: 'bg-rose-400',
  missing: 'bg-border-strong',
}

const TEXT: Record<Tone, string> = {
  logged_in: 'text-emerald-300',
  saved: 'text-sky-300',
  running: 'text-amber-300',
  expired: 'text-rose-300',
  failed: 'text-rose-300',
  missing: 'text-muted-foreground',
}

function toneOf(item: SessionInfo): Tone {
  if (item.login_state === 'running') return 'running'
  if (item.login_state === 'failed') return 'failed'
  if (item.expired) return 'expired'
  if (item.logged_in) return 'logged_in'
  if (item.status === 'saved') return 'saved'
  return 'missing'
}

function statusText(item: SessionInfo): string {
  const expiry = item.expires_at ? ` · expires ${formatDate(item.expires_at)}` : ''
  if (item.login_state === 'running') {
    return item.login_message ?? 'Waiting for you to sign in…'
  }
  if (item.login_state === 'failed') {
    return item.login_message ?? 'Sign-in failed. Try again.'
  }
  if (item.expired) {
    return `Session expired · sign in again${expiry}`
  }
  if (item.logged_in) {
    const saved = item.saved_at ? ` · saved ${formatDate(item.saved_at)}` : ''
    return `Signed in${saved}${expiry}`
  }
  if (item.status === 'saved') {
    return 'Session saved · not verified'
  }
  return item.access === 'required'
    ? 'Not signed in · sign-in recommended'
    : 'Not signed in · public search works'
}

export function PortalSessions() {
  const sessions = useSessions()
  const start = useStartLogin()
  const save = useSaveSession()
  const clear = useClearSession()
  const pushToast = useUiStore((state) => state.pushToast)
  const [importTarget, setImportTarget] = useState<SessionInfo | null>(null)

  const items = (sessions.data ?? []).filter(
    (item) => item.implemented && item.access !== 'none',
  )
  if (items.length === 0) return null

  const signedIn = items.filter(
    (item) => item.logged_in && !item.expired,
  ).length
  const pending = start.isPending || save.isPending || clear.isPending
  const ordered = [
    ...items.filter((item) => item.access === 'required'),
    ...items.filter((item) => item.access !== 'required'),
  ]

  const signIn = (item: SessionInfo, force: boolean) =>
    start.mutate(
      { platform: item.platform, force },
      {
        onSuccess: (result) =>
          pushToast(
            result.message ??
              `Sign in to ${item.label} in the browser window.`,
            result.status === 'failed' ? 'error' : 'info',
          ),
        onError: () =>
          pushToast(`Could not start the ${item.label} login.`, 'error'),
      },
    )

  const removeSession = (item: SessionInfo) =>
    clear.mutate(item.platform, {
      onSuccess: () => pushToast(`${item.label} session cleared.`, 'info'),
      onError: () =>
        pushToast(`Could not clear the ${item.label} session.`, 'error'),
    })

  return (
    <>
      <section
        className="border border-border bg-card"
        aria-label="Portal sessions"
      >
      <div className="flex flex-wrap items-center gap-2 border-b border-border px-3 py-2">
        <div className="min-w-0">
          <h2 className="text-xs font-semibold uppercase tracking-wide text-foreground">
            Portal sessions
          </h2>
          <p className="text-[10px] text-muted-foreground">
            {signedIn} of {items.length} signed in · saved sessions are reused
            automatically
          </p>
        </div>
        <Button
          size="sm"
          variant="ghost"
          className="ml-auto"
          onClick={() => void sessions.refetch()}
          disabled={sessions.isFetching}
          title="Refresh login status"
        >
          <RefreshCw
            className={cn('h-3 w-3', sessions.isFetching && 'opacity-60')}
          />
          Refresh
        </Button>
      </div>

      <div>
        {ordered.map((item) => {
          const tone = toneOf(item)
          const running = item.login_state === 'running'
          const saved = item.status === 'saved'
          return (
            <div
              key={item.platform}
              className="grid gap-2 border-b border-border px-3 py-2 last:border-b-0 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center"
            >
              <div className="flex min-w-0 items-start gap-2">
                <span
                  className={cn('mt-1 h-1.5 w-1.5 shrink-0', DOT[tone])}
                  aria-hidden="true"
                />
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-[11.5px] font-medium text-foreground">
                      {item.label}
                    </span>
                    <span className="border border-border px-1 text-[9px] uppercase tracking-wide text-muted-foreground">
                      {item.access === 'required' ? 'sign-in' : 'optional'}
                    </span>
                  </div>
                  <p
                    className={cn(
                      'truncate text-[10px] leading-relaxed',
                      TEXT[tone],
                    )}
                    title={statusText(item)}
                  >
                    {statusText(item)}
                  </p>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-1 sm:justify-end">
                {running ? (
                  <Button
                    size="sm"
                    disabled={save.isPending}
                    onClick={() =>
                      save.mutate(item.platform, {
                        onSuccess: (result) =>
                          pushToast(
                            result.message ?? 'Saving the current session…',
                            'info',
                          ),
                        onError: () =>
                          pushToast(
                            'Could not save the session. Is the window still open?',
                            'error',
                          ),
                      })
                    }
                  >
                    Save session
                  </Button>
                ) : (
                  <Button
                    size="sm"
                    variant={
                      saved || item.access !== 'required'
                        ? 'outline'
                        : 'default'
                    }
                    disabled={pending}
                    onClick={() => signIn(item, saved)}
                  >
                    {item.expired
                      ? 'Sign in again'
                      : saved
                        ? 'Refresh sign-in'
                        : 'Sign in'}
                  </Button>
                )}
                {!running ? (
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={pending}
                    onClick={() => setImportTarget(item)}
                    title={`Import a ${item.label} session from your browser`}
                  >
                    <FileDown className="h-3 w-3" />
                    Import
                  </Button>
                ) : null}
                {saved || running || item.login_state === 'failed' ? (
                  <Button
                    size="sm"
                    variant="ghost"
                    disabled={pending}
                    onClick={() => removeSession(item)}
                  >
                    {running ? 'Cancel' : 'Clear'}
                  </Button>
                ) : null}
              </div>
            </div>
          )
        })}
      </div>

      <p className="flex items-start gap-1.5 border-t border-border px-3 py-2 text-[10px] leading-relaxed text-muted-foreground">
        <ShieldCheck className="mt-0.5 h-3 w-3 shrink-0" />
        Sign-in opens a normal browser window (Chromium by default).
        TalentLink stores only the resulting browser session, never a password
        or OTP, and never signs in for you.
      </p>
      </section>

      {importTarget ? (
        <ImportSessionDialog
          session={importTarget}
          onClose={() => setImportTarget(null)}
        />
      ) : null}
    </>
  )
}
