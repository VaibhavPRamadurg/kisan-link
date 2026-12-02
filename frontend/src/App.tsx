import { BrowserRouter, Link, Route, Routes } from 'react-router-dom'

import { HealthPanel } from './components/HealthPanel'
import { AuthProvider } from './features/auth/AuthContext'
import { LoginPage } from './features/auth/LoginPage'
import { RegisterPage } from './features/auth/RegisterPage'
import { useAuth } from './features/auth/useAuth'

const notBuilt = [
  'Role-gated profiles & address book (Phase 1.3–1.4)',
  'Produce listings (Phase 2)',
  'Market prices with provenance (Phase 3)',
  'Crop identification demo foundation (Phase 4)',
  'Orders & simulated payment (Phase 5)',
  'Shared delivery & maps (Phase 6)',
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

function Layout() {
  const { status, user, logout } = useAuth()

  return (
    <div className="mx-auto flex min-h-svh max-w-3xl flex-col px-5 py-8">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-line pb-6">
        <div>
          <Link to="/" className="text-sm font-semibold tracking-wide text-field uppercase">
            Kisan Link
          </Link>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight">Community Platform</h1>
        </div>
        <nav aria-label="Account navigation" className="flex items-center gap-3 text-sm">
          {status === 'authenticated' && user ? (
            <>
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

      <main className="flex flex-1 flex-col gap-6 py-6">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
        </Routes>
      </main>

      <footer className="border-t border-line pt-4 text-sm text-muted">
        Phase 1.2 — Authentication vertical slice.
      </footer>
    </div>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Layout />
      </AuthProvider>
    </BrowserRouter>
  )
}
