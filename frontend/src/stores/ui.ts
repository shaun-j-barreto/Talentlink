import { create } from 'zustand'

export type View = 'dashboard' | 'applied' | 'settings'
export type ToastTone = 'info' | 'success' | 'error'

export interface Toast {
  id: number
  message: string
  tone: ToastTone
}

interface UiState {
  view: View
  activeSearchId: string | null
  selectedJobId: number | null
  advancedOpen: boolean
  toasts: Toast[]
  setView: (view: View) => void
  setActiveSearch: (searchId: string | null) => void
  selectJob: (jobId: number | null) => void
  setAdvancedOpen: (open: boolean) => void
  pushToast: (message: string, tone?: ToastTone) => void
  dismissToast: (id: number) => void
}

let toastId = 0

export const useUiStore = create<UiState>((set, get) => ({
  view: 'dashboard',
  activeSearchId: null,
  selectedJobId: null,
  advancedOpen: false,
  toasts: [],
  setView: (view) => set({ view }),
  setActiveSearch: (activeSearchId) =>
    set({ activeSearchId, selectedJobId: null }),
  selectJob: (selectedJobId) => set({ selectedJobId }),
  setAdvancedOpen: (advancedOpen) => set({ advancedOpen }),
  pushToast: (message, tone = 'info') => {
    const id = ++toastId
    set((state) => ({
      toasts: [...state.toasts.slice(-3), { id, message, tone }],
    }))
    window.setTimeout(() => get().dismissToast(id), 4500)
  },
  dismissToast: (id) =>
    set((state) => ({ toasts: state.toasts.filter((toast) => toast.id !== id) })),
}))
