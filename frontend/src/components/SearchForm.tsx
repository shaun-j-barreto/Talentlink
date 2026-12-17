import { useEffect, useRef, useState } from 'react'
import { ChevronDown, Search, SlidersHorizontal } from 'lucide-react'

import { usePlatforms } from '@/api/queries'
import type {
  AppSettings,
  JdMode,
  Recency,
  SearchFilters,
  SearchParams,
} from '@/api/types'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Checkbox, Input, Label, Select } from '@/components/ui/input'
import { cn } from '@/lib/utils'

export interface FormState {
  keywords: string
  location: string
  locations: string
  recencyType: Recency['type']
  hours: number
  days: number
  from: string
  to: string
  platforms: string[]
  experienceMin: string
  experienceMax: string
  remote: 'any' | 'remote' | 'onsite'
  jd: JdMode
  maxPerPlatform: number
  titleInclude: string
  titleExclude: string
  companiesInclude: string
  companiesExclude: string
  skillsAny: string
  skillsAll: string
  minScore: number
  includeUnknownDates: boolean
}

function toDateInput(date: Date): string {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

export function defaultForm(settings?: AppSettings): FormState {
  const today = new Date()
  const weekAgo = new Date(today.getTime() - 6 * 86_400_000)
  const recency = settings?.defaults.recency ?? { type: 'days', value: 7 }
  return {
    keywords: (settings?.defaults.keywords ?? []).join(', '),
    location: settings?.defaults.location ?? 'India',
    locations: '',
    recencyType: recency.type,
    hours: recency.type === 'hours' ? recency.value : 24,
    days: recency.type === 'days' ? recency.value : 7,
    from: recency.type === 'custom' ? recency.from : toDateInput(weekAgo),
    to: recency.type === 'custom' ? recency.to : toDateInput(today),
    platforms: settings?.defaults.platforms ?? ['naukri'],
    experienceMin: '',
    experienceMax: '',
    remote: 'any',
    jd: settings?.defaults.jd_mode ?? 'lazy',
    maxPerPlatform: settings?.defaults.max_per_platform ?? 100,
    titleInclude: '',
    titleExclude: '',
    companiesInclude: '',
    companiesExclude: '',
    skillsAny: '',
    skillsAll: '',
    minScore: settings?.filters.min_score ?? 0,
    includeUnknownDates: settings?.filters.include_unknown_dates ?? false,
  }
}

function splitList(value: string): string[] {
  return value
    .split(/[,\n]/)
    .map((item) => item.trim())
    .filter(Boolean)
    .slice(0, 20)
}

function buildRecency(form: FormState): Recency {
  switch (form.recencyType) {
    case 'today':
      return { type: 'today' }
    case 'hours':
      return { type: 'hours', value: Math.max(1, form.hours) }
    case 'custom':
      return { type: 'custom', from: form.from, to: form.to }
    case 'days':
    default:
      return { type: 'days', value: Math.max(1, form.days) }
  }
}

function optionalExperience(value: string): number | null {
  if (value.trim() === '') return null
  const parsed = Number(value)
  if (!Number.isFinite(parsed)) return null
  return Math.max(0, Math.min(60, Math.round(parsed)))
}

export function toSearchParams(form: FormState): SearchParams {
  const filters: SearchFilters = {
    title_include: splitList(form.titleInclude),
    title_exclude: splitList(form.titleExclude),
    companies_include: splitList(form.companiesInclude),
    companies_exclude: splitList(form.companiesExclude),
    skills_any: splitList(form.skillsAny),
    skills_all: splitList(form.skillsAll),
    min_score: form.minScore,
    include_unknown_dates: form.includeUnknownDates,
  }
  return {
    keywords: splitList(form.keywords),
    location: form.location.trim() || null,
    locations: splitList(form.locations),
    recency: buildRecency(form),
    platforms: form.platforms,
    experience_min: optionalExperience(form.experienceMin),
    experience_max: optionalExperience(form.experienceMax),
    remote: form.remote === 'any' ? null : form.remote === 'remote',
    filters,
    jd: form.jd,
    max_per_platform: form.maxPerPlatform,
  }
}

export function validateForm(form: FormState): string | null {
  if (splitList(form.keywords).length === 0) {
    return 'Add at least one keyword, for example "devops" or "backend engineer".'
  }
  if (form.platforms.length === 0) {
    return 'Select at least one portal.'
  }
  if (form.recencyType === 'custom') {
    if (!form.from || !form.to) return 'Choose both dates for the custom range.'
    if (form.to < form.from) return 'The end date must be on or after the start date.'
  }
  if (form.location.trim() === '' && form.remote !== 'remote') {
    return 'Add a location or choose remote-only.'
  }
  const expMin = optionalExperience(form.experienceMin)
  const expMax = optionalExperience(form.experienceMax)
  if (expMin !== null && expMax !== null && expMin > expMax) {
    return 'Experience minimum cannot exceed the maximum.'
  }
  return null
}

export function formFromParams(params: SearchParams): FormState {
  const recency = params.recency
  return {
    ...defaultForm(),
    keywords: params.keywords.join(', '),
    location: params.location ?? '',
    locations: params.locations.join(', '),
    recencyType: recency.type,
    hours: recency.type === 'hours' ? recency.value : 24,
    days: recency.type === 'days' ? recency.value : 7,
    from: recency.type === 'custom' ? recency.from : defaultForm().from,
    to: recency.type === 'custom' ? recency.to : defaultForm().to,
    platforms: params.platforms,
    experienceMin:
      params.experience_min === null ? '' : String(params.experience_min),
    experienceMax:
      params.experience_max === null ? '' : String(params.experience_max),
    remote:
      params.remote === null ? 'any' : params.remote ? 'remote' : 'onsite',
    jd: params.jd,
    maxPerPlatform: params.max_per_platform,
    titleInclude: params.filters.title_include.join(', '),
    titleExclude: params.filters.title_exclude.join(', '),
    companiesInclude: params.filters.companies_include.join(', '),
    companiesExclude: params.filters.companies_exclude.join(', '),
    skillsAny: params.filters.skills_any.join(', '),
    skillsAll: params.filters.skills_all.join(', '),
    minScore: params.filters.min_score,
    includeUnknownDates: params.filters.include_unknown_dates,
  }
}

interface SearchFormProps {
  settings?: AppSettings
  initial?: FormState
  submitLabel?: string
  busy?: boolean
  defaultOpenAdvanced?: boolean
  onSubmit: (params: SearchParams) => void
}

export function SearchForm({
  settings,
  initial,
  submitLabel = 'Find jobs',
  busy = false,
  defaultOpenAdvanced = false,
  onSubmit,
}: SearchFormProps) {
  const platforms = usePlatforms()
  const [form, setForm] = useState<FormState>(initial ?? defaultForm(settings))
  const [error, setError] = useState<string | null>(null)
  const initialized = useRef(false)
  const [advanced, setAdvanced] = useState(defaultOpenAdvanced)

  useEffect(() => {
    if (!settings || initialized.current) return
    initialized.current = true
    setForm((current) =>
      initial
        ? current
        : {
            ...current,
            keywords: current.keywords || settings.defaults.keywords.join(', '),
            location: settings.defaults.location,
            recencyType: settings.defaults.recency.type,
            hours:
              settings.defaults.recency.type === 'hours'
                ? settings.defaults.recency.value
                : current.hours,
            days:
              settings.defaults.recency.type === 'days'
                ? settings.defaults.recency.value
                : current.days,
            platforms: settings.defaults.platforms,
            jd: settings.defaults.jd_mode,
            maxPerPlatform: settings.defaults.max_per_platform,
            minScore: settings.filters.min_score,
            includeUnknownDates: settings.filters.include_unknown_dates,
          },
    )
  }, [settings, initial])

  const set = <K extends keyof FormState>(key: K, value: FormState[K]) =>
    setForm((current) => ({ ...current, [key]: value }))

  const togglePlatform = (id: string) => {
    setForm((current) => ({
      ...current,
      platforms: current.platforms.includes(id)
        ? current.platforms.filter((item) => item !== id)
        : [...current.platforms, id],
    }))
  }

  const available = platforms.data ?? []
  const implemented = available.filter((item) => item.implemented)
  const soon = available.filter((item) => !item.implemented)
  const keywordCount = splitList(form.keywords).length
  const selectedCaps = implemented
    .filter((item) => form.platforms.includes(item.id))
    .map((item) => item.max_keywords)
  const keywordCap = selectedCaps.length ? Math.min(...selectedCaps) : 5

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault()
    const message = validateForm(form)
    if (message) {
      setError(message)
      return
    }
    setError(null)
    onSubmit(toSearchParams(form))
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="border border-border bg-card"
    >
      <div className="flex flex-wrap items-center gap-2 border-b border-border px-4 py-2.5">
        <span className="flex items-center gap-1.5 text-xs font-semibold text-foreground">
          <Search className="h-3.5 w-3.5 text-primary" />
          New search
        </span>
        <span className="hidden text-[11px] text-muted-foreground sm:inline">
          Scans portals, dedupes, and ranks. Nothing is applied for you.
        </span>
        <button
          type="button"
          onClick={() => setAdvanced((value) => !value)}
          className={cn(
            'ml-auto inline-flex items-center gap-1.5 px-2 py-1 text-[11px] font-medium',
            advanced
              ? 'bg-accent text-accent-foreground'
              : 'text-muted-foreground hover:bg-muted hover:text-foreground',
          )}
        >
          <SlidersHorizontal className="h-3 w-3" />
          Filters
          <ChevronDown
            className={cn('h-3 w-3', advanced && 'rotate-180')}
          />
        </button>
      </div>

      <div className="grid gap-3 p-4 md:grid-cols-12">
        <div className="md:col-span-6">
          <Label htmlFor="keywords">Keywords</Label>
          <Input
            id="keywords"
            className="mt-1"
            value={form.keywords}
            onChange={(event) => set('keywords', event.target.value)}
            placeholder="devops, site reliability, platform engineer"
            autoComplete="off"
          />
          <p className="mt-1 text-[10px] text-muted-foreground">
            {keywordCount > keywordCap ? (
              <span className="text-amber-300">
                {keywordCount} keywords entered; these portals search the first{' '}
                {keywordCap}. Extra keywords are ignored for this run.
              </span>
            ) : (
              <>
                Comma separated. Each keyword is searched separately (up to{' '}
                {keywordCap} per portal).
              </>
            )}
          </p>
        </div>

        <div className="md:col-span-3">
          <Label htmlFor="location">Search area</Label>
          <Input
            id="location"
            className="mt-1"
            value={form.location}
            onChange={(event) => set('location', event.target.value)}
            placeholder="India"
            autoComplete="off"
          />
        </div>

        <div className="md:col-span-3 grid grid-cols-2 gap-2">
          <div>
            <Label htmlFor="posted">Posted</Label>
            <Select
              id="posted"
              className="mt-1"
              value={form.recencyType}
              onChange={(event) =>
                set('recencyType', event.target.value as Recency['type'])
              }
            >
              <option value="today">Today</option>
              <option value="hours">Hours</option>
              <option value="days">Days</option>
              <option value="custom">Custom</option>
            </Select>
          </div>
          <div>
            {form.recencyType === 'hours' ? (
              <>
                <Label htmlFor="hours">Hours</Label>
                <Input
                  id="hours"
                  type="number"
                  min={1}
                  max={720}
                  className="mt-1"
                  value={form.hours}
                  onChange={(event) =>
                    set('hours', Number(event.target.value) || 1)
                  }
                />
              </>
            ) : form.recencyType === 'days' ? (
              <>
                <Label htmlFor="days">Days</Label>
                <Input
                  id="days"
                  type="number"
                  min={1}
                  max={365}
                  className="mt-1"
                  value={form.days}
                  onChange={(event) =>
                    set('days', Number(event.target.value) || 1)
                  }
                />
              </>
            ) : form.recencyType === 'today' ? (
              <div className="flex h-9 items-end pb-2 text-[11px] text-muted-foreground">
                Since midnight
              </div>
            ) : (
              <div className="flex h-9 items-end pb-2 text-[11px] text-muted-foreground">
                Pick dates below
              </div>
            )}
          </div>
        </div>

        <div className="md:col-span-12">
          <Label htmlFor="locations">Only in these locations (optional)</Label>
          <Input
            id="locations"
            className="mt-1"
            value={form.locations}
            onChange={(event) => set('locations', event.target.value)}
            placeholder="Bangalore, Delhi, Mumbai"
            autoComplete="off"
          />
          <p className="mt-1 text-[10px] text-muted-foreground">
            Comma separated. Jobs must match one of these places, using common
            aliases such as Bangalore/Bengaluru and Delhi NCR. Leave blank to
            keep the whole search area.
          </p>
        </div>

        {form.recencyType === 'custom' ? (
          <div className="grid gap-2 md:col-span-4 md:col-start-9 md:grid-cols-2">
            <div>
              <Label htmlFor="from">From</Label>
              <Input
                id="from"
                type="date"
                className="mt-1"
                value={form.from}
                max={form.to || undefined}
                onChange={(event) => set('from', event.target.value)}
              />
            </div>
            <div>
              <Label htmlFor="to">To</Label>
              <Input
                id="to"
                type="date"
                className="mt-1"
                value={form.to}
                min={form.from || undefined}
                onChange={(event) => set('to', event.target.value)}
              />
            </div>
          </div>
        ) : null}
      </div>

      <div className="border-t border-border px-4 py-3">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="mr-1 text-[11px] font-medium text-muted-foreground">
            Portals
          </span>
          {implemented.map((platform) => {
            const selected = form.platforms.includes(platform.id)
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
                title={platform.note || platform.label}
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
          {soon.map((platform) => (
            <span
              key={platform.id}
              className="inline-flex items-center gap-1.5 border border-dashed border-border px-2.5 py-1 text-[11px] text-muted-foreground"
              title={platform.note || `${platform.label} ships in a later milestone`}
            >
              {platform.label}
              <Badge variant="outline" className="px-1 py-0 text-[9px]">
                soon
              </Badge>
            </span>
          ))}
        </div>
      </div>

      {advanced ? (
        <div className="grid gap-3 border-t border-border bg-muted/40 p-4 md:grid-cols-12">
          <div className="md:col-span-3">
            <Label htmlFor="titleInclude">Title must include</Label>
            <Input
              id="titleInclude"
              className="mt-1"
              value={form.titleInclude}
              onChange={(event) => set('titleInclude', event.target.value)}
              placeholder="devops, sre"
            />
          </div>
          <div className="md:col-span-3">
            <Label htmlFor="titleExclude">Title must exclude</Label>
            <Input
              id="titleExclude"
              className="mt-1"
              value={form.titleExclude}
              onChange={(event) => set('titleExclude', event.target.value)}
              placeholder="intern, manager"
            />
          </div>
          <div className="md:col-span-3">
            <Label htmlFor="skillsAny">Skills (any)</Label>
            <Input
              id="skillsAny"
              className="mt-1"
              value={form.skillsAny}
              onChange={(event) => set('skillsAny', event.target.value)}
              placeholder="kubernetes, terraform"
            />
          </div>
          <div className="md:col-span-3">
            <Label htmlFor="skillsAll">Skills (all)</Label>
            <Input
              id="skillsAll"
              className="mt-1"
              value={form.skillsAll}
              onChange={(event) => set('skillsAll', event.target.value)}
              placeholder="aws, linux"
            />
          </div>

          <div className="md:col-span-3">
            <Label htmlFor="companiesInclude">Companies include</Label>
            <Input
              id="companiesInclude"
              className="mt-1"
              value={form.companiesInclude}
              onChange={(event) => set('companiesInclude', event.target.value)}
              placeholder="Acme, Globex"
            />
          </div>
          <div className="md:col-span-3">
            <Label htmlFor="companiesExclude">Companies exclude</Label>
            <Input
              id="companiesExclude"
              className="mt-1"
              value={form.companiesExclude}
              onChange={(event) => set('companiesExclude', event.target.value)}
              placeholder="Staffing agency"
            />
          </div>
          <div className="md:col-span-4">
            <Label>Experience range</Label>
            <div className="mt-1 grid grid-cols-2 gap-2">
              <Input
                id="experienceMin"
                aria-label="Minimum experience"
                type="number"
                min={0}
                max={60}
                value={form.experienceMin}
                onChange={(event) =>
                  set('experienceMin', event.target.value)
                }
                placeholder="From"
              />
              <Input
                id="experienceMax"
                aria-label="Maximum experience"
                type="number"
                min={0}
                max={60}
                value={form.experienceMax}
                onChange={(event) =>
                  set('experienceMax', event.target.value)
                }
                placeholder="To"
              />
            </div>
          </div>
          <div className="md:col-span-2">
            <Label htmlFor="workMode">Work mode</Label>
            <Select
              id="workMode"
              className="mt-1"
              value={form.remote}
              onChange={(event) =>
                set('remote', event.target.value as FormState['remote'])
              }
            >
              <option value="any">Any</option>
              <option value="remote">Remote only</option>
              <option value="onsite">On-site / hybrid</option>
            </Select>
          </div>
          <div className="md:col-span-2">
            <Label htmlFor="minScore">Min score</Label>
            <Select
              id="minScore"
              className="mt-1"
              value={String(form.minScore)}
              onChange={(event) => set('minScore', Number(event.target.value))}
            >
              <option value="0">Any</option>
              <option value="0.25">0.25</option>
              <option value="0.5">0.50</option>
              <option value="0.65">0.65</option>
              <option value="0.75">0.75</option>
            </Select>
          </div>

          <div className="flex flex-wrap items-end gap-4 md:col-span-6">
            <label className="flex items-center gap-2 text-[11px] text-muted-foreground">
              <Checkbox
                checked={form.includeUnknownDates}
                onChange={(event) =>
                  set('includeUnknownDates', event.target.checked)
                }
              />
              Keep jobs with unknown post dates
            </label>
          </div>
          <div className="md:col-span-2">
            <Label htmlFor="jd">Job description</Label>
            <Select
              id="jd"
              className="mt-1"
              value={form.jd}
              onChange={(event) => set('jd', event.target.value as JdMode)}
            >
              <option value="lazy">Fetch on demand</option>
              <option value="none">Skip descriptions</option>
              <option value="eager">Fetch during scan</option>
            </Select>
          </div>
          <div className="md:col-span-2">
            <Label htmlFor="maxPerPlatform">Max per portal</Label>
            <Input
              id="maxPerPlatform"
              type="number"
              min={1}
              max={500}
              className="mt-1"
              value={form.maxPerPlatform}
              onChange={(event) =>
                set('maxPerPlatform', Number(event.target.value) || 100)
              }
            />
          </div>
        </div>
      ) : null}

      <div className="flex flex-wrap items-center gap-3 border-t border-border px-4 py-3">
        {error ? (
          <p className="mr-auto text-[11px] font-medium text-rose-300">{error}</p>
        ) : (
          <p className="mr-auto text-[11px] text-muted-foreground">
            Naukri is live. More portals arrive in later milestones. Nothing is
            applied for you.
          </p>
        )}
        <Button type="submit" disabled={busy} className="min-w-28">
          <Search className="h-3.5 w-3.5" />
          {busy ? 'Starting…' : submitLabel}
        </Button>
      </div>
    </form>
  )
}
