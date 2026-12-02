import { BrowserRouter, Link, Route, Routes } from 'react-router-dom'

import { AppShell } from './components/AppShell'
import { HealthPanel } from './components/HealthPanel'
import { AuthProvider } from './features/auth/AuthContext'
import { LoginPage } from './features/auth/LoginPage'
import { ProtectedRoute } from './features/auth/ProtectedRoute'
import { RegisterPage } from './features/auth/RegisterPage'
import { getHomePathForRole } from './features/auth/roleHome'
import { UnauthorizedPage } from './features/auth/UnauthorizedPage'
import { useAuth } from './features/auth/useAuth'
import { ListingDetailPage } from './features/listings/ListingDetailPage'
import { ProfilePage } from './features/users/ProfilePage'
import { RoleWorkspacePage } from './features/workspaces/RoleWorkspacePage'

const notBuilt = [
  'Produce listings (Phase 2)',
  'Market prices with provenance (Phase 3)',
  'Crop identification demo foundation (Phase 4)',
  'Orders & simulated payment (Phase 5)',
  'Shared delivery & maps (Phase 6)',
  'Notifications & analytics (Phase 7)',
]

function HomePage() {
  const { status, user } = useAuth()

  return (
    <div className="flex flex-col gap-6">
      <section aria-labelledby="account-status" className="rounded-lg border border-line bg-card p-5">
        <h2 id="account-status" className="text-lg font-semibold">
          Account session
        </h2>
        {status === 'loading' ? (
          <p className="mt-2 text-sm text-muted">Checking active session...</p>
        ) : user ? (
          <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-sm font-medium text-ink">
                Signed in as <span className="font-semibold">{user.full_name}</span> ({user.email})
              </p>
              <p className="mt-1 text-xs text-muted">
                Active role:{' '}
                <span className="rounded bg-field/15 px-2 py-0.5 font-semibold uppercase text-field-dark">
                  {user.role}
                </span>
              </p>
            </div>
            <Link
              to={getHomePathForRole(user.role)}
              className="rounded-md bg-field px-3.5 py-2 text-sm font-semibold text-white hover:bg-field-dark"
            >
              Open {user.role} workspace
            </Link>
          </div>
        ) : (
          <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-muted">You are not signed in yet.</p>
            <div className="flex gap-2">
              <Link
                to="/login"
                className="rounded-md bg-field px-3.5 py-2 text-sm font-semibold text-white hover:bg-field-dark"
              >
                Sign in
              </Link>
              <Link
                to="/register"
                className="rounded-md border border-line bg-paper px-3.5 py-2 text-sm font-semibold text-ink hover:bg-line/40"
              >
                Create account
              </Link>
            </div>
          </div>
        )}
      </section>

      <HealthPanel />

      <section aria-labelledby="scope-heading" className="rounded-lg border border-line bg-card p-5">
        <h2 id="scope-heading" className="text-lg font-semibold">
          Not built yet
        </h2>
        <ul className="mt-3 grid gap-2 sm:grid-cols-2">
          {notBuilt.map((item) => (
            <li key={item} className="rounded-md bg-paper px-3 py-2 text-sm">
              {item}
            </li>
          ))}
        </ul>
        <p className="mt-4 text-sm text-muted">
          Prices, crop identification, delivery, and payments do not have results to show. Nothing
          on this page is a live market quote, a diagnosis, or a payment.
        </p>
      </section>
    </div>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppShell>
          <Routes>
            <Route path="/" element={<HomePage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route
              path="/farmer"
              element={
                <ProtectedRoute allowedRoles={['farmer']}>
                  <RoleWorkspacePage role="farmer" />
                </ProtectedRoute>
              }
            />
            <Route
              path="/consumer"
              element={
                <ProtectedRoute allowedRoles={['consumer']}>
                  <RoleWorkspacePage role="consumer" />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin"
              element={
                <ProtectedRoute allowedRoles={['admin']}>
                  <RoleWorkspacePage role="admin" />
                </ProtectedRoute>
              }
            />
            <Route
              path="/profile"
              element={
                <ProtectedRoute>
                  <ProfilePage />
                </ProtectedRoute>
              }
            />
            <Route path="/listings/:listingId" element={<ListingDetailPage />} />
            <Route path="/unauthorized" element={<UnauthorizedPage />} />
          </Routes>
        </AppShell>
      </AuthProvider>
    </BrowserRouter>
  )
}
