import {
  Activity,
  LayoutDashboard,
  LogOut,
  Sprout,
  Store,
  User as UserIcon,
} from 'lucide-react'
import type { ReactNode } from 'react'
import { Link, NavLink } from 'react-router-dom'

import { getHomePathForRole } from '../features/auth/roleHome'
import type { UserRole } from '../features/auth/types'
import { useAuth } from '../features/auth/useAuth'

interface NavItem {
  to: string
  label: string
  icon: typeof Store
}

function getNavItems(role: UserRole): NavItem[] {
  const workspaceLabel =
    role === 'farmer'
      ? 'Farmer Portal'
      : role === 'consumer'
        ? 'Consumer Portal'
        : 'Admin Operations'

  return [
    { to: '/', label: 'Marketplace', icon: Store },
    { to: getHomePathForRole(role), label: workspaceLabel, icon: LayoutDashboard },
    { to: '/profile', label: 'Profile', icon: UserIcon },
    { to: '/status', label: 'Status', icon: Activity },
  ]
}

export function AppShell({ children }: { children: ReactNode }) {
  const { status, user, logout } = useAuth()
  const navItems = user ? getNavItems(user.role) : []

  return (
    <div className="flex min-h-svh flex-col bg-paper text-ink">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-4 focus:left-4 focus:z-50 focus:rounded-md focus:bg-field focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white focus:shadow-lg"
      >
        Skip to main content
      </a>

      <header className="sticky top-0 z-40 border-b border-line bg-card/95 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-3.5">
          <Link to="/" className="group flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-field text-white shadow-sm transition group-hover:bg-field-dark">
              <Sprout className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <span className="block text-base font-bold tracking-tight text-ink">Kisan Link</span>
              <span className="block text-[11px] font-medium text-muted">
                Direct Farm Marketplace &amp; Mandi Intelligence
              </span>
            </div>
          </Link>

          <nav
            aria-label="Primary navigation"
            className="flex flex-wrap items-center gap-1.5 text-sm"
          >
            {status === 'authenticated' && user ? (
              <>
                {navItems.map((item) => {
                  const Icon = item.icon
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === '/'}
                      className={({ isActive }) =>
                        `inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium transition ${
                          isActive
                            ? 'bg-field/12 text-field-dark'
                            : 'text-ink/80 hover:bg-paper hover:text-field'
                        }`
                      }
                    >
                      <Icon className="h-4 w-4" aria-hidden="true" />
                      {item.label}
                    </NavLink>
                  )
                })}
                <span className="ml-1 rounded-full border border-field/25 bg-field/10 px-2.5 py-0.5 text-xs font-semibold uppercase tracking-wide text-field-dark">
                  {user.role}
                </span>
                <button
                  type="button"
                  onClick={() => void logout()}
                  className="ml-1 inline-flex items-center gap-1.5 rounded-lg border border-line bg-card px-3 py-1.5 font-medium text-ink transition hover:bg-paper"
                >
                  <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                  Sign out
                </button>
              </>
            ) : (
              <>
                <NavLink
                  to="/"
                  end
                  className={({ isActive }) =>
                    `inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium transition ${
                      isActive ? 'bg-field/12 text-field-dark' : 'text-ink/80 hover:text-field'
                    }`
                  }
                >
                  <Store className="h-4 w-4" aria-hidden="true" />
                  Marketplace
                </NavLink>
                <NavLink
                  to="/status"
                  className={({ isActive }) =>
                    `inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium transition ${
                      isActive ? 'bg-field/12 text-field-dark' : 'text-ink/80 hover:text-field'
                    }`
                  }
                >
                  <Activity className="h-4 w-4" aria-hidden="true" />
                  Status
                </NavLink>
                <Link
                  to="/login"
                  className="rounded-lg px-3 py-1.5 font-medium text-ink transition hover:bg-paper hover:text-field"
                >
                  Sign in
                </Link>
                <Link
                  to="/register"
                  className="rounded-lg bg-field px-3.5 py-1.5 font-semibold text-white shadow-sm transition hover:bg-field-dark"
                >
                  Get started
                </Link>
              </>
            )}
          </nav>
        </div>
      </header>

      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-8 px-5 py-7"
      >
        {children}
      </main>

      <footer className="border-t border-line bg-card/60">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-5 py-5 text-xs text-muted">
          <p>
            Kisan Link — Verified Agmarknet mandi intelligence, OpenStreetMap shared logistics, and
            clearly labelled simulated checkout.
          </p>
          <Link to="/status" className="font-medium text-field hover:underline">
            System health &amp; truthfulness disclosures
          </Link>
        </div>
      </footer>
    </div>
  )
}
