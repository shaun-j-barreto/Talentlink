import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react'

import { cn } from '@/lib/utils'
import { useUiStore } from '@/stores/ui'

const TONES = {
  info: {
    icon: Info,
    className: 'border-border text-foreground',
    iconClass: 'text-muted-foreground',
  },
  success: {
    icon: CheckCircle2,
    className: 'border-emerald-900 text-emerald-300',
    iconClass: 'text-emerald-400',
  },
  error: {
    icon: AlertCircle,
    className: 'border-rose-900 text-rose-300',
    iconClass: 'text-rose-400',
  },
} as const

export function Toasts() {
  const toasts = useUiStore((state) => state.toasts)
  const dismiss = useUiStore((state) => state.dismissToast)

  if (toasts.length === 0) return null

  return (
    <div className="pointer-events-none fixed bottom-4 right-4 z-50 flex w-[min(380px,calc(100vw-2rem))] flex-col gap-2">
      {toasts.map((toast) => {
        const tone = TONES[toast.tone]
        const Icon = tone.icon
        return (
          <div
            key={toast.id}
            className={cn(
              'pointer-events-auto flex items-start gap-2 border bg-card p-3 text-xs',
              tone.className,
            )}
            role="status"
          >
            <Icon className={cn('mt-0.5 h-3.5 w-3.5 shrink-0', tone.iconClass)} />
            <p className="flex-1 leading-relaxed">{toast.message}</p>
            <button
              type="button"
              onClick={() => dismiss(toast.id)}
              className="mt-0.5 text-muted-foreground hover:text-foreground"
              aria-label="Dismiss"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )
      })}
    </div>
  )
}
