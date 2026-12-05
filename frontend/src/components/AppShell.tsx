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
import { LanguageSwitcher } from '../features/i18n/LanguageSwitcher'
import type { TranslationKey } from '../features/i18n/translations/en'
import { useLanguage } from '../features/i18n/useLanguage'
import { ThemeToggle } from '../features/theme/ThemeToggle'

interface NavItem {
  to: string
  labelKey: TranslationKey
  icon: typeof Store
}

function getNavItems(role: UserRole): NavItem[] {
  const workspaceKey: TranslationKey =
    role === 'farmer'
      ? 'nav.farmerPortal'
      : role === 'consumer'
        ? 'nav.consumerPortal'
        : 'nav.adminPortal'

  return [
    { to: '/', labelKey: 'nav.marketplace', icon: Store },
    { to: getHomePathForRole(role), labelKey: workspaceKey, icon: LayoutDashboard },
    { to: '/profile', labelKey: 'nav.profile', icon: UserIcon },
    { to: '/status', labelKey: 'nav.status', icon: Activity },
  ]
}

export function AppShell({ children }: { children: ReactNode }) {
  const { status, user, logout } = useAuth()
  const { t, translateRole } = useLanguage()
  const navItems = user ? getNavItems(user.role) : []

  return (
    <div className="flex min-h-svh flex-col bg-paper text-ink">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-4 focus:left-4 focus:z-50 focus:rounded-md focus:bg-field focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white focus:shadow-lg"
      >
        {t('nav.skipToMain')}
      </a>

      <header className="sticky top-0 z-40 border-b border-line bg-card/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-3.5">
          <Link to="/" className="group flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-field text-white shadow-sm transition group-hover:bg-field-dark">
              <Sprout className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <span className="font-display block text-lg leading-tight font-bold tracking-tight text-ink">
                {t('brand.name')}
              </span>
              <span className="block text-[11px] font-medium text-muted">
                {t('brand.tagline')}
              </span>
            </div>
          </Link>

          <nav
            aria-label="Primary navigation"
            className="flex flex-wrap items-center gap-1.5 text-sm"
          >
            <LanguageSwitcher />
            <ThemeToggle />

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
                            ? 'bg-field/15 text-field-ink'
                            : 'text-ink/80 hover:bg-surface hover:text-field-ink'
                        }`
                      }
                    >
                      <Icon className="h-4 w-4" aria-hidden="true" />
                      {t(item.labelKey)}
                    </NavLink>
                  )
                })}
                <span className="ml-1 rounded-full border border-field/30 bg-field/12 px-2.5 py-0.5 text-xs font-semibold tracking-wide text-field-ink uppercase">
                  {translateRole(user.role)}
                </span>
                <button
                  type="button"
                  onClick={() => void logout()}
                  className="ml-1 inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-line bg-card px-3 py-1.5 font-medium text-ink transition hover:bg-surface"
                >
                  <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                  {t('nav.signOut')}
                </button>
              </>
            ) : (
              <>
                <NavLink
                  to="/"
                  end
                  className={({ isActive }) =>
                    `inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium transition ${
                      isActive
                        ? 'bg-field/15 text-field-ink'
                        : 'text-ink/80 hover:bg-surface hover:text-field-ink'
                    }`
                  }
                >
                  <Store className="h-4 w-4" aria-hidden="true" />
                  {t('nav.marketplace')}
                </NavLink>
                <NavLink
                  to="/status"
                  className={({ isActive }) =>
                    `inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium transition ${
                      isActive
                        ? 'bg-field/15 text-field-ink'
                        : 'text-ink/80 hover:bg-surface hover:text-field-ink'
                    }`
                  }
                >
                  <Activity className="h-4 w-4" aria-hidden="true" />
                  {t('nav.status')}
                </NavLink>
                <Link
                  to="/login"
                  className="rounded-lg px-3 py-1.5 font-medium text-ink transition hover:bg-surface hover:text-field-ink"
                >
                  {t('nav.signIn')}
                </Link>
                <Link
                  to="/register"
                  className="rounded-lg bg-field px-3.5 py-1.5 font-semibold text-white shadow-sm transition hover:bg-field-dark"
                >
                  {t('nav.getStarted')}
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
          <p>{t('footer.summary')}</p>
          <Link to="/status" className="font-medium text-field-ink hover:underline">
            {t('footer.statusLink')}
          </Link>
        </div>
      </footer>
    </div>
  )
}
