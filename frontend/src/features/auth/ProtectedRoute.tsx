import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router-dom'

import type { UserRole } from './types'
import { UnauthorizedPage } from './UnauthorizedPage'
import { useAuth } from './useAuth'

interface ProtectedRouteProps {
  allowedRoles?: UserRole[]
  children: ReactNode
}

export function ProtectedRoute({ allowedRoles, children }: ProtectedRouteProps) {
  const { status, user } = useAuth()
  const location = useLocation()

  if (status === 'loading') {
    return (
      <section
        role="status"
        aria-live="polite"
        className="rounded-lg border border-line bg-card p-6 text-sm text-muted"
      >
        Checking your session...
      </section>
    )
  }

  if (status === 'unauthenticated' || !user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return <UnauthorizedPage requiredRoles={allowedRoles} />
  }

  return <>{children}</>
}
