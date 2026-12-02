import { Link } from 'react-router-dom'

import { getHomePathForRole } from './roleHome'
import type { UserRole } from './types'
import { useAuth } from './useAuth'

interface UnauthorizedPageProps {
  requiredRoles?: UserRole[]
}

export function UnauthorizedPage({ requiredRoles }: UnauthorizedPageProps) {
  const { user } = useAuth()
  const homePath = user ? getHomePathForRole(user.role) : '/'

  return (
    <section
      aria-labelledby="unauthorized-heading"
      role="alert"
      className="mx-auto w-full max-w-lg rounded-lg border border-clay/40 bg-card p-6"
    >
      <p className="text-xs font-semibold tracking-wide text-clay uppercase">Access restricted</p>
      <h2 id="unauthorized-heading" className="mt-1 text-2xl font-semibold tracking-tight">
        You do not have permission to view this page
      </h2>
      <p className="mt-2 text-sm text-muted">
        {user ? (
          <>
            You are currently signed in as <span className="font-semibold text-ink">{user.role}</span>.
            {requiredRoles && requiredRoles.length > 0 ? (
              <>
                {' '}
                This workspace is restricted to{' '}
                <span className="font-semibold text-ink">{requiredRoles.join(' / ')}</span> accounts.
              </>
            ) : null}
          </>
        ) : (
          'Sign in with an authorized account to continue.'
        )}
      </p>
      <p className="mt-2 text-xs text-muted">
        Authorization is enforced on the server; hiding or showing routes in the browser is only a
        usability layer.
      </p>
      <div className="mt-5 flex flex-wrap gap-3">
        <Link
          to={homePath}
          className="rounded-md bg-field px-4 py-2 text-sm font-semibold text-white hover:bg-field-dark"
        >
          Go to my workspace
        </Link>
        <Link
          to="/"
          className="rounded-md border border-line bg-paper px-4 py-2 text-sm font-medium text-ink hover:bg-line/40"
        >
          System status
        </Link>
      </div>
    </section>
  )
}
