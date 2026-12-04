import type { ReactNode } from 'react'
import { Link, NavLink } from 'react-router-dom'

import { getHomePathForRole } from '../features/auth/roleHome'
import type { UserRole } from '../features/auth/types'
import { useAuth } from '../features/auth/useAuth'

interface NavItem {
  to: string
  label: string
}

function getNavItems(role: UserRole): NavItem[] {
  switch (role) {
    case 'farmer':
      return [
        { to: '/farmer', label: 'Farmer workspace' },
        { to: '/profile', label: 'Profile' },
        { to: '/', label: 'Status' },
      ]
    case 'consumer':
      return [
        { to: '/consumer', label: 'Consumer workspace' },
        { to: '/profile', label: 'Profile' },
        { to: '/', label: 'Status' },
      ]
    case 'admin':
      return [
        { to: '/admin', label: 'Admin operations' },
        { to: '/profile', label: 'Profile' },
        { to: '/', label: 'Status' },
      ]
  }
}

export function AppShell({ children }: { children: ReactNode }) {
  const { status, user, logout } = useAuth()
  const navItems = user ? getNavItems(user.role) : []

  return (
    <div className="mx-auto flex min-h-svh max-w-4xl flex-col px-5 py-8">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-4 focus:left-4 focus:z-50 focus:rounded-md focus:bg-field focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white focus:shadow-lg"
      >
        Skip to main content
      </a>

      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-line pb-5">
        <div>
          <Link
            to={user ? getHomePathForRole(user.role) : '/'}
            className="text-sm font-semibold tracking-wide text-field uppercase"
          >
            Kisan Link
          </Link>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">
            Community Platform
          </h1>
        </div>

        <nav aria-label="Primary navigation" className="flex flex-wrap items-center gap-3 text-sm">
          {status === 'authenticated' && user ? (
            <>
              {navItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end
                  className={({ isActive }) =>
                    `rounded-md px-3 py-1.5 font-medium transition ${
                      isActive
                        ? 'bg-field/15 text-field-dark'
                        : 'text-ink hover:bg-paper hover:text-field'
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              ))}
              <span className="rounded-md bg-paper px-2.5 py-1 text-xs font-semibold uppercase text-field-dark">
                {user.role}
              </span>
              <button
                type="button"
                onClick={() => void logout()}
                className="rounded-md border border-line bg-card px-3 py-1.5 font-medium text-ink hover:bg-paper"
              >
                Sign out
              </button>
            </>
          ) : (
            <>
              <NavLink
                to="/"
                end
                className={({ isActive }) =>
                  `rounded-md px-3 py-1.5 font-medium ${
                    isActive ? 'bg-field/15 text-field-dark' : 'text-ink hover:text-field'
                  }`
                }
              >
                Status
              </NavLink>
              <Link to="/login" className="font-medium text-ink hover:text-field">
                Sign in
              </Link>
              <Link
                to="/register"
                className="rounded-md bg-field px-3 py-1.5 font-semibold text-white hover:bg-field-dark"
              >
                Register
              </Link>
            </>
          )}
        </nav>
      </header>

      <main id="main-content" tabIndex={-1} className="flex flex-1 flex-col gap-6 py-6">
        {children}
      </main>

      <footer className="border-t border-line pt-4 text-sm text-muted">
        Kisan Link Release 1 — Payments are simulated; crop identification uses a demo fallback;
        external live market feeds, carriers, and email/SMS providers remain disabled.
      </footer>
    </div>
  )
}
