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

const releaseBoundaries = [
  'Simulated payments only — no real gateway charges or stored card/UPI credentials',
  'Crop identification uses a labelled demo/unavailable fallback (no trained model active)',
  'Market prices carry explicit provenance — no unapproved live third-party feed',
  'Shared delivery requires passing all 6 transparent feasibility checks before assignment',
  'In-app notifications are active; external email and SMS delivery remain disabled',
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
          Release 1 truthfulness boundaries
        </h2>
        <ul className="mt-3 grid gap-2 sm:grid-cols-2">
          {releaseBoundaries.map((item) => (
            <li key={item} className="rounded-md bg-paper px-3 py-2 text-sm">
              {item}
            </li>
          ))}
        </ul>
        <p className="mt-4 text-sm text-muted">
          Every workflow discloses its current data provenance and operating limits. Nothing in
          Release 1 processes live payments, real-time carrier tracking, or trained AI diagnoses.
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
