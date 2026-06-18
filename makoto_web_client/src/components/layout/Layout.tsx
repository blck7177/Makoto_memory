import { Outlet } from 'react-router-dom'
import { Header } from './Header'
import { HeaderOverlay } from './HeaderOverlay'

export function Layout() {
  return (
    <div className="min-h-screen bg-background">
      <Header />
      <HeaderOverlay />
      <main className="flex-1">
        <Outlet />
      </main>
    </div>
  )
}