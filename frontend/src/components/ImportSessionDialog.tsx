import { useEffect, useState } from 'react'
import type { ChangeEvent } from 'react'
import { ShieldAlert, Upload, X } from 'lucide-react'

import { ApiError } from '@/api/client'
import { useImportSession } from '@/api/queries'
import type { SessionInfo } from '@/api/types'
import { Button } from '@/components/ui/button'
import { Input, Label, Textarea } from '@/components/ui/input'
import { useUiStore } from '@/stores/ui'

export function ImportSessionDialog({
  session,
  onClose,
}: {
  session: SessionInfo
  onClose: () => void
}) {
  const [raw, setRaw] = useState('')
  const [browser, setBrowser] = useState('Brave')
  const [fileName, setFileName] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const importSession = useImportSession()
  const pushToast = useUiStore((state) => state.pushToast)

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !importSession.isPending) onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [importSession.isPending, onClose])

  const close = () => {
    if (!importSession.isPending) onClose()
  }

  const readFile = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (!file) return
    try {
      setRaw(await file.text())
      setFileName(file.name)
      setError(null)
    } catch {
      setError('Could not read that file.')
    }
  }

  const submit = () => {
    setError(null)
    if (!raw.trim()) {
      setError('Paste a cookie export first.')
      return
    }
    importSession.mutate(
      { platform: session.platform, raw, browser },
      {
        onSuccess: (result) => {
          const noun = result.imported === 1 ? 'cookie' : 'cookies'
          pushToast(
            `Imported ${result.imported} ${noun} for ${session.label}.`,
            'success',
          )
          onClose()
        },
        onError: (mutationError) =>
          setError(
            mutationError instanceof ApiError
              ? mutationError.message
              : 'Could not import this session.',
          ),
      },
    )
  }

  return (
    <div
      className="fixed inset-0 z-40 flex items-center justify-center bg-black/75 p-3"
      role="presentation"
      onClick={close}
    >
      <div
        className="flex max-h-[90vh] w-full max-w-2xl flex-col border border-border bg-background"
        role="dialog"
        aria-modal="true"
        aria-labelledby="import-session-title"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-start justify-between border-b border-border px-4 py-3">
          <div>
            <h2
              id="import-session-title"
              className="text-sm font-semibold text-foreground"
            >
              Import {session.label} session
            </h2>
            <p className="text-[10.5px] text-muted-foreground">
              Use the session from your normal browser when automated sign-in
              is blocked.
            </p>
          </div>
          <button
            type="button"
            onClick={close}
            className="p-1 text-muted-foreground hover:bg-muted hover:text-foreground"
            aria-label="Close import dialog"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="min-h-0 flex-1 space-y-3 overflow-y-auto p-4">
          <ol className="list-decimal space-y-1 pl-4 text-[11px] leading-relaxed text-muted-foreground">
            <li>
              Sign in to <span className="text-foreground">{session.label}</span>{' '}
              in Brave — Google or email/password both work there.
            </li>
            <li>
              Open <span className="text-foreground">Cookie-Editor</span> on the
              portal page, then <span className="text-foreground">Export</span>{' '}
              → <span className="text-foreground">JSON</span>.
            </li>
            <li>Paste it below, or choose the downloaded file.</li>
          </ol>

          <div>
            <Label htmlFor="import-file">Cookie export file</Label>
            <Input
              id="import-file"
              type="file"
              accept=".json,application/json"
              className="mt-1 cursor-pointer"
              onChange={readFile}
            />
            {fileName ? (
              <p className="mt-1 text-[10px] text-muted-foreground">
                Loaded {fileName}
              </p>
            ) : null}
          </div>

          <div>
            <Label htmlFor="import-raw">Cookie JSON</Label>
            <Textarea
              id="import-raw"
              className="mt-1 min-h-40 font-mono text-[11px]"
              value={raw}
              onChange={(event) => {
                setRaw(event.target.value)
                setError(null)
              }}
              placeholder='[{"name": "li_at", "value": "…", "domain": ".linkedin.com"}]'
              spellCheck={false}
            />
          </div>

          <div className="max-w-xs">
            <Label htmlFor="import-browser">Exported from</Label>
            <Input
              id="import-browser"
              className="mt-1"
              value={browser}
              onChange={(event) => setBrowser(event.target.value)}
              maxLength={40}
              placeholder="Brave"
            />
          </div>

          <p className="flex items-start gap-1.5 border border-amber-900 bg-amber-950/30 px-3 py-2 text-[10px] leading-relaxed text-amber-200">
            <ShieldAlert className="mt-0.5 h-3 w-3 shrink-0" />
            Cookie exports contain live session tokens. Anyone with this JSON
            can access the account. It stays on this machine, only cookies for
            this portal are kept, and Clear removes them.
          </p>

          {error ? (
            <p className="border border-rose-900 bg-rose-950/40 px-3 py-2 text-xs text-rose-300">
              {error}
            </p>
          ) : null}
        </div>

        <div className="flex flex-wrap items-center gap-2 border-t border-border p-3">
          <Button onClick={submit} disabled={!raw.trim() || importSession.isPending}>
            <Upload className="h-3 w-3" />
            Import session
          </Button>
          <Button
            variant="ghost"
            onClick={close}
            disabled={importSession.isPending}
          >
            Cancel
          </Button>
          <span className="ml-auto text-[10px] text-muted-foreground">
            Brave / Cookie-Editor JSON
          </span>
        </div>
      </div>
    </div>
  )
}
