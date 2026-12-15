import { useState } from 'react'
import { RotateCcw, Save, ShieldCheck } from 'lucide-react'

import {
  useAppSettings,
  useClearSession,
  usePlatforms,
  useResetSettings,
  useSaveSettings,
  useSessions,
  useStartLogin,
} from '@/api/queries'
import type { AppSettings, JdMode, Recency } from '@/api/types'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Checkbox, Input, Label, Select } from '@/components/ui/input'
import { cn } from '@/lib/utils'
import { useUiStore } from '@/stores/ui'

function splitList(value: string): string[] {
  return value
    .split(/[,\n]/)
    .map((item) => item.trim())
    .filter(Boolean)
}

function RecencyEditor({
  recency,
  onChange,
}: {
  recency: Recency
  onChange: (recency: Recency) => void
}) {
  return (
    <div className="grid grid-cols-2 gap-2">
      <Select
        aria-label="Default recency"
        value={recency.type}
        onChange={(event) => {
          const type = event.target.value as Recency['type']
          if (type === 'today') onChange({ type: 'today' })
          else if (type === 'hours') onChange({ type: 'hours', value: 24 })
          else if (type === 'days') onChange({ type: 'days', value: 7 })
          else {
            const today = new Date()
            const weekAgo = new Date(today.getTime() - 6 * 86_400_000)
            const fmt = (date: Date) =>
              `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
            onChange({ type: 'custom', from: fmt(weekAgo), to: fmt(today) })
          }
        }}
      >
        <option value="today">Today</option>
        <option value="hours">Last N hours</option>
        <option value="days">Last N days</option>
        <option value="custom">Custom range</option>
      </Select>
      {recency.type === 'hours' || recency.type === 'days' ? (
        <Input
          aria-label="Default recency value"
          type="number"
          min={1}
          max={recency.type === 'hours' ? 720 : 365}
          value={recency.value}
          onChange={(event) =>
            onChange({
              type: recency.type,
              value: Math.max(1, Number(event.target.value) || 1),
            } as Recency)
          }
        />
      ) : recency.type === 'custom' ? (
        <div className="grid grid-cols-2 gap-1">
          <Input
            aria-label="Custom from"
            type="date"
            value={recency.from}
            onChange={(event) =>
              onChange({ ...recency, from: event.target.value })
            }
          />
          <Input
            aria-label="Custom to"
            type="date"
            value={recency.to}
            onChange={(event) => onChange({ ...recency, to: event.target.value })}
          />
        </div>
      ) : (
        <div className="flex items-center text-[10px] text-muted-foreground">
          Since midnight
        </div>
      )}
    </div>
  )
}

function WeightInput({
  label,
  value,
  onChange,
}: {
  label: string
  value: number
  onChange: (value: number) => void
}) {
  return (
    <div>
      <Label>{label}</Label>
      <div className="mt-1 flex items-center gap-2">
        <input
          type="range"
          min={0}
          max={1}
          step={0.05}
          value={value}
          onChange={(event) => onChange(Number(event.target.value))}
          className="h-1.5 w-full cursor-pointer accent-primary"
          aria-label={`${label} weight`}
        />
        <span className="w-9 text-right text-[10px] tabular-nums text-muted-foreground">
          {value.toFixed(2)}
        </span>
      </div>
    </div>
  )
}

function PortalSessions() {
  const sessions = useSessions()
  const start = useStartLogin()
  const clear = useClearSession()
  const pushToast = useUiStore((state) => state.pushToast)
  const items = (sessions.data ?? []).filter((item) => item.requires_login)

  if (items.length === 0) return null

  return (
    <Card>
      <CardHeader>
        <CardTitle>Portal sessions</CardTitle>
      </CardHeader>
      <CardContent className="space-y-2">
        <p className="text-[10px] leading-relaxed text-muted-foreground">
          Sign in yourself in the Firefox window. TalentLink stores only the
          resulting browser session, never a password, and never signs in for
          you.
        </p>
        {items.map((item) => {
          const running = item.login_state === 'running'
          const saved = item.status === 'saved'
          return (
            <div
              key={item.platform}
              className="flex flex-wrap items-center gap-2 border border-border px-3 py-2"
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
              <span className="text-xs font-medium text-foreground">
                {item.label}
              </span>
              <span className="text-[10px] text-muted-foreground">
                {running
                  ? item.login_message ?? 'Waiting for sign-in…'
                  : saved
                    ? 'Session saved'
                    : 'No saved session'}
              </span>
              <div className="ml-auto flex items-center gap-1">
                <Button
                  size="sm"
                  variant={saved ? 'outline' : 'default'}
                  disabled={running || start.isPending}
                  onClick={() =>
                    start.mutate(
                      { platform: item.platform, force: saved },
                      {
                        onSuccess: (result) =>
                          pushToast(
                            result.message ??
                              `Sign in to ${item.label} in the Firefox window.`,
                            result.status === 'failed' ? 'error' : 'info',
                          ),
                        onError: () =>
                          pushToast(
                            `Could not start the ${item.label} login.`,
                            'error',
                          ),
                      },
                    )
                  }
                >
                  {running ? 'Waiting…' : saved ? 'Refresh sign-in' : 'Sign in'}
                </Button>
                {saved || item.login_state === 'failed' ? (
                  <Button
                    size="sm"
                    variant="ghost"
                    disabled={running || clear.isPending}
                    onClick={() =>
                      clear.mutate(item.platform, {
                        onSuccess: () =>
                          pushToast(`${item.label} session cleared.`, 'info'),
                        onError: () =>
                          pushToast(
                            `Could not clear the ${item.label} session.`,
                            'error',
                          ),
                      })
                    }
                  >
                    Clear
                  </Button>
                ) : null}
              </div>
            </div>
          )
        })}
      </CardContent>
    </Card>
  )
}

export function SettingsPage() {
  const settings = useAppSettings()

  if (settings.isLoading) {
    return (
      <div className="mx-auto max-w-3xl space-y-3">
        <div className="skeleton h-7 w-40" />
        <div className="skeleton h-56" />
        <div className="skeleton h-56" />
      </div>
    )
  }

  if (settings.isError || !settings.data) {
    return (
      <div className="mx-auto max-w-md border border-rose-900 bg-rose-950/40 p-5 text-center">
        <p className="text-xs font-medium text-rose-300">
          Could not load settings.
        </p>
        <Button
          variant="outline"
          size="sm"
          className="mt-3"
          onClick={() => settings.refetch()}
        >
          Retry
        </Button>
      </div>
    )
  }

  return <SettingsEditor initial={settings.data} />
}

function SettingsEditor({ initial }: { initial: AppSettings }) {
  const platforms = usePlatforms()
  const save = useSaveSettings()
  const reset = useResetSettings()
  const pushToast = useUiStore((state) => state.pushToast)
  const [draft, setDraft] = useState(initial)
  const [dirty, setDirty] = useState(false)

  const update = (fn: (current: AppSettings) => AppSettings) => {
    setDraft(fn)
    setDirty(true)
  }

  const recency = draft.defaults.recency
  const implemented = (platforms.data ?? []).filter((item) => item.implemented)

  const togglePlatform = (id: string) => {
    update((current) => {
      const selected = current.defaults.platforms
      const next = selected.includes(id)
        ? selected.filter((item) => item !== id)
        : [...selected, id]
      return {
        ...current,
        defaults: {
          ...current.defaults,
          platforms: next.length > 0 ? next : ['naukri'],
        },
      }
    })
  }

  const handleSave = () => {
    save.mutate(draft, {
      onSuccess: (data) => {
        setDraft(data)
        setDirty(false)
        pushToast('Settings saved.', 'success')
      },
      onError: () => pushToast('Could not save settings.', 'error'),
    })
  }

  const handleReset = () => {
    reset.mutate(undefined, {
      onSuccess: (data) => {
        setDraft(data)
        setDirty(false)
        pushToast('Settings reset to defaults.', 'info')
      },
      onError: () => pushToast('Could not reset settings.', 'error'),
    })
  }

  return (
    <div className="mx-auto max-w-3xl space-y-3 pb-10">
      <div className="flex flex-wrap items-end gap-2">
        <div className="mr-auto">
          <h1 className="text-lg font-semibold tracking-tight text-foreground">
            Settings
          </h1>
          <p className="mt-0.5 text-xs text-muted-foreground">
            Defaults for new searches and how results are ranked.
          </p>
        </div>
        <Badge variant="success">
          <ShieldCheck className="h-2.5 w-2.5" />
          Stored locally
        </Badge>
        {dirty ? (
          <Badge variant="warning">Unsaved changes</Badge>
        ) : null}
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Search defaults</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <Label htmlFor="default-keywords">Default keywords</Label>
            <Input
              id="default-keywords"
              className="mt-1"
              value={draft.defaults.keywords.join(', ')}
              onChange={(event) =>
                update((current) => ({
                  ...current,
                  defaults: {
                    ...current.defaults,
                    keywords: splitList(event.target.value),
                  },
                }))
              }
              placeholder="devops, sre"
            />
          </div>
          <div>
            <Label htmlFor="default-location">Default location</Label>
            <Input
              id="default-location"
              className="mt-1"
              value={draft.defaults.location}
              onChange={(event) =>
                update((current) => ({
                  ...current,
                  defaults: {
                    ...current.defaults,
                    location: event.target.value,
                  },
                }))
              }
            />
          </div>
          <div>
            <Label>Default recency</Label>
            <div className="mt-1">
              <RecencyEditor
                recency={recency}
                onChange={(next) =>
                  update((current) => ({
                    ...current,
                    defaults: { ...current.defaults, recency: next },
                  }))
                }
              />
            </div>
          </div>

          <div className="sm:col-span-2">
            <Label>Portals to search</Label>
            <div className="mt-1 flex flex-wrap gap-1.5">
              {implemented.map((platform) => {
                const selected = draft.defaults.platforms.includes(platform.id)
                return (
                  <button
                    key={platform.id}
                    type="button"
                    aria-pressed={selected}
                    onClick={() => togglePlatform(platform.id)}
                    className={cn(
                      'inline-flex items-center gap-1.5 border px-2.5 py-1 text-[11px] font-medium',
                      selected
                        ? 'border-primary bg-accent text-accent-foreground'
                        : 'border-border bg-transparent text-muted-foreground hover:border-border-strong hover:text-foreground',
                    )}
                  >
                    <span
                      className={cn(
                        'h-1.5 w-1.5',
                        selected ? 'bg-primary' : 'bg-border-strong',
                      )}
                    />
                    {platform.label}
                  </button>
                )
              })}
            </div>
          </div>

          <div>
            <Label htmlFor="default-jd">Job descriptions</Label>
            <Select
              id="default-jd"
              className="mt-1"
              value={draft.defaults.jd_mode}
              onChange={(event) =>
                update((current) => ({
                  ...current,
                  defaults: {
                    ...current.defaults,
                    jd_mode: event.target.value as JdMode,
                  },
                }))
              }
            >
              <option value="lazy">Fetch on demand</option>
              <option value="none">Skip descriptions</option>
              <option value="eager">Fetch during scan</option>
            </Select>
          </div>
          <div>
            <Label htmlFor="default-max">Max jobs per portal</Label>
            <Input
              id="default-max"
              className="mt-1"
              type="number"
              min={1}
              max={500}
              value={draft.defaults.max_per_platform}
              onChange={(event) =>
                update((current) => ({
                  ...current,
                  defaults: {
                    ...current.defaults,
                    max_per_platform: Math.max(
                      1,
                      Number(event.target.value) || 100,
                    ),
                  },
                }))
              }
            />
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Result filters</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-2">
          {(
            [
              ['title_include', 'Title must include', 'devops, sre'],
              ['title_exclude', 'Title must exclude', 'intern, manager'],
              ['companies_include', 'Companies include', 'Acme, Globex'],
              ['companies_exclude', 'Companies exclude', 'Staffing agency'],
              ['skills_any', 'Skills (any)', 'kubernetes, terraform'],
              ['skills_all', 'Skills (all)', 'aws, linux'],
            ] as const
          ).map(([key, label, placeholder]) => (
            <div key={key}>
              <Label htmlFor={`filter-${key}`}>{label}</Label>
              <Input
                id={`filter-${key}`}
                className="mt-1"
                value={draft.filters[key].join(', ')}
                onChange={(event) =>
                  update((current) => ({
                    ...current,
                    filters: {
                      ...current.filters,
                      [key]: splitList(event.target.value),
                    },
                  }))
                }
                placeholder={placeholder}
              />
            </div>
          ))}
          <div>
            <Label htmlFor="filter-min-score">Minimum match score</Label>
            <Select
              id="filter-min-score"
              className="mt-1"
              value={String(draft.filters.min_score)}
              onChange={(event) =>
                update((current) => ({
                  ...current,
                  filters: {
                    ...current.filters,
                    min_score: Number(event.target.value),
                  },
                }))
              }
            >
              <option value="0">Any</option>
              <option value="0.25">0.25</option>
              <option value="0.5">0.50</option>
              <option value="0.65">0.65</option>
              <option value="0.75">0.75</option>
            </Select>
          </div>
          <label className="flex items-end gap-2 pb-1 text-[11px] text-muted-foreground">
            <Checkbox
              checked={draft.filters.include_unknown_dates}
              onChange={(event) =>
                update((current) => ({
                  ...current,
                  filters: {
                    ...current.filters,
                    include_unknown_dates: event.target.checked,
                  },
                }))
              }
            />
            Keep jobs with unknown post dates
          </label>
        </CardContent>
      </Card>

      <PortalSessions />

      <Card>
        <CardHeader>
          <CardTitle>Scoring weights</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <WeightInput
            label="Title match"
            value={draft.scoring.title}
            onChange={(value) =>
              update((current) => ({
                ...current,
                scoring: { ...current.scoring, title: value },
              }))
            }
          />
          <WeightInput
            label="Skills match"
            value={draft.scoring.skills}
            onChange={(value) =>
              update((current) => ({
                ...current,
                scoring: { ...current.scoring, skills: value },
              }))
            }
          />
          <WeightInput
            label="Location match"
            value={draft.scoring.location}
            onChange={(value) =>
              update((current) => ({
                ...current,
                scoring: { ...current.scoring, location: value },
              }))
            }
          />
          <WeightInput
            label="Recency"
            value={draft.scoring.recency}
            onChange={(value) =>
              update((current) => ({
                ...current,
                scoring: { ...current.scoring, recency: value },
              }))
            }
          />
          <p className="text-[10px] leading-relaxed text-muted-foreground sm:col-span-2">
            Weights are relative. They affect ordering and the minimum-score
            filter, not whether a job is stored.
          </p>
        </CardContent>
      </Card>

      <div className="flex items-center justify-between gap-2">
        <Button
          variant="ghost"
          size="sm"
          onClick={handleReset}
          disabled={reset.isPending}
        >
          <RotateCcw className="h-3 w-3" />
          Reset defaults
        </Button>
        <Button onClick={handleSave} disabled={save.isPending || !dirty}>
          <Save className="h-3.5 w-3.5" />
          {save.isPending ? 'Saving…' : 'Save settings'}
        </Button>
      </div>
    </div>
  )
}
