import { Header } from '@/components/Header'
import { Toasts } from '@/components/Toasts'
import { ApplicationsPage } from '@/components/ApplicationsPage'
import { Dashboard } from '@/components/Dashboard'
import { SettingsPage } from '@/components/SettingsPage'
import { useUiStore } from '@/stores/ui'

export default function App() {
  const view = useUiStore((state) => state.view)

  return (
    <div className="min-h-dvh bg-background">
      <Header />
      <main className="mx-auto max-w-[1600px] px-3 py-4 lg:px-6">
        {view === 'settings' ? (
          <SettingsPage />
        ) : view === 'applied' ? (
          <ApplicationsPage />
        ) : (
          <Dashboard />
        )}
      </main>
      <Toasts />
    </div>
  )
}
