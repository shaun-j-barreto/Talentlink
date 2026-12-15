export interface PlatformStyle {
  label: string
  badge: string
  dot: string
}

export const PLATFORM_STYLES: Record<string, PlatformStyle> = {
  naukri: {
    label: 'Naukri',
    badge: 'border-sky-900 bg-sky-950/50 text-sky-300',
    dot: 'bg-sky-400',
  },
  linkedin: {
    label: 'LinkedIn',
    badge: 'border-blue-900 bg-blue-950/50 text-blue-300',
    dot: 'bg-blue-400',
  },
  indeed: {
    label: 'Indeed',
    badge: 'border-indigo-900 bg-indigo-950/50 text-indigo-300',
    dot: 'bg-indigo-400',
  },
  wellfound: {
    label: 'Wellfound',
    badge: 'border-rose-900 bg-rose-950/50 text-rose-300',
    dot: 'bg-rose-400',
  },
  hirist: {
    label: 'Hirist',
    badge: 'border-violet-900 bg-violet-950/50 text-violet-300',
    dot: 'bg-violet-400',
  },
  glassdoor: {
    label: 'Glassdoor',
    badge: 'border-emerald-900 bg-emerald-950/50 text-emerald-300',
    dot: 'bg-emerald-400',
  },
  instahyre: {
    label: 'Instahyre',
    badge: 'border-amber-900 bg-amber-950/50 text-amber-300',
    dot: 'bg-amber-400',
  },
  cutshort: {
    label: 'Cutshort',
    badge: 'border-fuchsia-900 bg-fuchsia-950/50 text-fuchsia-300',
    dot: 'bg-fuchsia-400',
  },
  fake: {
    label: 'Demo',
    badge: 'border-border-strong bg-muted text-muted-foreground',
    dot: 'bg-border-strong',
  },
  company: {
    label: 'Company site',
    badge: 'border-border-strong bg-muted text-muted-foreground',
    dot: 'bg-border-strong',
  },
  referral: {
    label: 'Referral',
    badge: 'border-emerald-900 bg-emerald-950/40 text-emerald-300',
    dot: 'bg-emerald-400',
  },
  other: {
    label: 'Other',
    badge: 'border-border-strong bg-muted text-muted-foreground',
    dot: 'bg-border-strong',
  },
}

export function platformStyle(id: string): PlatformStyle {
  return (
    PLATFORM_STYLES[id] ?? {
      label: id.charAt(0).toUpperCase() + id.slice(1),
      badge: 'border-border bg-muted text-muted-foreground',
      dot: 'bg-border-strong',
    }
  )
}
