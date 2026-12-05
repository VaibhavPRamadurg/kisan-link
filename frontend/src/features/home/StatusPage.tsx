import { Link } from 'react-router-dom'

import { HealthPanel } from '../../components/HealthPanel'
import { getHomePathForRole } from '../auth/roleHome'
import { useAuth } from '../auth/useAuth'
import { useLanguage } from '../i18n/useLanguage'

const releaseBoundaries = [
  'Official Govt. of India Agmarknet daily mandi prices synced via Admin or CLI',
  'Interactive OpenStreetMap pin-drop addresses and Admin dispatch map (not live GPS tracking)',
  'Test/simulated checkout only — no real payment gateway charges or stored card/UPI details',
  'Crop photo scanner offers optional AI visual suggestions (unverified) or sample preview mode — never a disease diagnosis',
  'Shared delivery batches require passing all 6 feasibility checks before assignment',
  'In-app notifications active; external email and SMS providers remain disabled',
]

export function StatusPage() {
  const { status, user } = useAuth()
  const { t, translateRole } = useLanguage()

  return (
    <div className="flex flex-col gap-6">
      <section
        aria-labelledby="account-status"
        className="rounded-xl border border-line bg-card p-6 shadow-xs"
      >
        <h1 id="account-status" className="text-xl font-bold tracking-tight text-ink">
          {t('status.heading')}
        </h1>
        {status === 'loading' ? (
          <p className="mt-2 text-sm text-muted">{t('status.checking')}</p>
        ) : user ? (
          <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-sm font-medium text-ink">
                {t('status.signedInAs')} <span className="font-semibold">{user.full_name}</span> (
                {user.email})
              </p>
              <p className="mt-1 text-xs text-muted">
                {t('status.activeRole')}{' '}
                <span className="rounded-full bg-field/15 px-2.5 py-0.5 font-semibold text-field-ink uppercase">
                  {translateRole(user.role)}
                </span>
              </p>
            </div>
            <Link
              to={getHomePathForRole(user.role)}
              className="rounded-lg bg-field px-4 py-2 text-sm font-semibold text-white hover:bg-field-dark"
            >
              {t('home.openPortal', { role: translateRole(user.role) })}
            </Link>
          </div>
        ) : (
          <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-muted">{t('status.notSignedIn')}</p>
            <div className="flex gap-2">
              <Link
                to="/login"
                className="rounded-lg bg-field px-4 py-2 text-sm font-semibold text-white hover:bg-field-dark"
              >
                {t('nav.signIn')}
              </Link>
              <Link
                to="/register"
                className="rounded-lg border border-line bg-paper px-4 py-2 text-sm font-semibold text-ink hover:bg-line/40"
              >
                {t('status.createAccount')}
              </Link>
            </div>
          </div>
        )}
      </section>

      <HealthPanel />

      <section
        aria-labelledby="scope-heading"
        className="rounded-xl border border-line bg-card p-6 shadow-xs"
      >
        <h2 id="scope-heading" className="text-lg font-semibold text-ink">
          {t('status.boundariesHeading')}
        </h2>
        <ul className="mt-3 grid gap-2.5 sm:grid-cols-2">
          {releaseBoundaries.map((item) => (
            <li key={item} className="rounded-lg bg-paper px-3.5 py-2.5 text-sm text-ink">
              {item}
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}
