export interface PlatformStyle {
  label: string
  badge: string
  dot: string
}

export const PLATFORM_STYLES: Record<string, PlatformStyle> = {
  naukri: {
    label: 'Naukri',
    badge: 'border-sky-200 bg-sky-50 text-sky-700',
    dot: 'bg-sky-500',
  },
  linkedin: {
    label: 'LinkedIn',
    badge: 'border-blue-200 bg-blue-50 text-blue-700',
    dot: 'bg-blue-600',
  },
  indeed: {
    label: 'Indeed',
    badge: 'border-indigo-200 bg-indigo-50 text-indigo-700',
    dot: 'bg-indigo-500',
  },
  wellfound: {
    label: 'Wellfound',
    badge: 'border-rose-200 bg-rose-50 text-rose-700',
    dot: 'bg-rose-500',
  },
  hirist: {
    label: 'Hirist',
    badge: 'border-violet-200 bg-violet-50 text-violet-700',
    dot: 'bg-violet-500',
  },
  glassdoor: {
    label: 'Glassdoor',
    badge: 'border-emerald-200 bg-emerald-50 text-emerald-700',
    dot: 'bg-emerald-500',
  },
  instahyre: {
    label: 'Instahyre',
    badge: 'border-amber-200 bg-amber-50 text-amber-700',
    dot: 'bg-amber-500',
  },
  cutshort: {
    label: 'Cutshort',
    badge: 'border-fuchsia-200 bg-fuchsia-50 text-fuchsia-700',
    dot: 'bg-fuchsia-500',
  },
  fake: {
    label: 'Demo',
    badge: 'border-slate-200 bg-slate-50 text-slate-600',
    dot: 'bg-slate-400',
  },
}

export function platformStyle(id: string): PlatformStyle {
  return (
    PLATFORM_STYLES[id] ?? {
      label: id.charAt(0).toUpperCase() + id.slice(1),
      badge: 'border-slate-200 bg-slate-50 text-slate-600',
      dot: 'bg-slate-400',
    }
  )
}
