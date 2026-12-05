import { Link } from 'react-router-dom'

import { useLanguage } from '../i18n/useLanguage'
import { getHomePathForRole } from './roleHome'
import type { UserRole } from './types'
import { useAuth } from './useAuth'

interface UnauthorizedPageProps {
  requiredRoles?: UserRole[]
}

export function UnauthorizedPage({ requiredRoles }: UnauthorizedPageProps) {
  const { user } = useAuth()
  const { t, translateRole } = useLanguage()
  const homePath = user ? getHomePathForRole(user.role) : '/'

  return (
    <section
      aria-labelledby="unauthorized-heading"
      role="alert"
      className="mx-auto w-full max-w-lg rounded-lg border border-clay/40 bg-card p-6"
    >
      <p className="text-xs font-semibold tracking-wide text-clay uppercase">
        {t('auth.unauthorizedHeading')}
      </p>
      <h2 id="unauthorized-heading" className="mt-1 text-2xl font-semibold tracking-tight">
        {t('auth.unauthorizedBody')}
      </h2>
      <p className="mt-2 text-sm text-muted">
        {user ? (
          <>
            {t('status.signedInAs')}{' '}
            <span className="font-semibold text-ink">{translateRole(user.role)}</span>.
            {requiredRoles && requiredRoles.length > 0 ? (
              <>
                {' '}
                (
                <span className="font-semibold text-ink">
                  {requiredRoles.map((r) => translateRole(r)).join(' / ')}
                </span>
                )
              </>
            ) : null}
          </>
        ) : (
          t('auth.loginSubtitle')
        )}
      </p>
      <div className="mt-5 flex flex-wrap gap-3">
        <Link
          to={homePath}
          className="rounded-md bg-field px-4 py-2 text-sm font-semibold text-white hover:bg-field-dark"
        >
          {user ? t('home.goToPortal', { role: translateRole(user.role) }) : t('nav.signIn')}
        </Link>
        <Link
          to="/"
          className="rounded-md border border-line bg-paper px-4 py-2 text-sm font-medium text-ink hover:bg-line/40"
        >
          {t('auth.goHome')}
        </Link>
      </div>
    </section>
  )
}
