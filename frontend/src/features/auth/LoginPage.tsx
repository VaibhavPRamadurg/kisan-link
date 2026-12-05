import { useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'

import { ApiError } from '../../api/client'
import { useLanguage } from '../i18n/useLanguage'
import { getHomePathForRole } from './roleHome'
import { useAuth } from './useAuth'

interface LoginLocationState {
  from?: string
}

export function LoginPage() {
  const { login } = useAuth()
  const { t } = useLanguage()
  const navigate = useNavigate()
  const location = useLocation()
  const fromPath = (location.state as LoginLocationState | null)?.from

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setErrorMessage(null)

    if (!email.trim() || !password) {
      setErrorMessage('Enter both your email and password.')
      return
    }

    setSubmitting(true)
    try {
      const signedInUser = await login({ email: email.trim(), password })
      navigate(fromPath ?? getHomePathForRole(signedInUser.role), { replace: true })
    } catch (error) {
      if (error instanceof ApiError) {
        setErrorMessage(error.message)
      } else {
        setErrorMessage('Could not sign in right now. Please try again.')
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section
      aria-labelledby="login-heading"
      className="mx-auto w-full max-w-md rounded-2xl border border-line bg-card p-7 shadow-sm"
    >
      <h2 id="login-heading" className="text-2xl font-bold tracking-tight text-ink">
        {t('auth.loginHeading')}
      </h2>
      <p className="mt-1 text-sm text-muted">{t('auth.loginSubtitle')}</p>

      {errorMessage ? (
        <div
          role="alert"
          className="mt-4 rounded-xl border border-clay/40 bg-clay/10 px-3.5 py-2.5 text-sm text-clay"
        >
          {errorMessage}
        </div>
      ) : null}

      <form onSubmit={handleSubmit} className="mt-5 flex flex-col gap-4" noValidate>
        <div>
          <label htmlFor="login-email" className="block text-sm font-medium text-ink">
            {t('auth.email')}
          </label>
          <input
            id="login-email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="mt-1 w-full rounded-xl border border-line bg-paper px-3.5 py-2.5 text-sm text-ink transition focus:border-field"
          />
        </div>

        <div>
          <label htmlFor="login-password" className="block text-sm font-medium text-ink">
            {t('auth.password')}
          </label>
          <input
            id="login-password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="mt-1 w-full rounded-xl border border-line bg-paper px-3.5 py-2.5 text-sm text-ink transition focus:border-field"
          />
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="mt-1 cursor-pointer rounded-xl bg-field px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-field-dark disabled:cursor-not-allowed disabled:opacity-60"
        >
          {submitting ? t('auth.signingIn') : t('nav.signIn')}
        </button>
      </form>

      <p className="mt-5 text-sm text-muted">
        {t('auth.newToKisan')}{' '}
        <Link to="/register" className="font-semibold text-field-ink underline">
          {t('auth.createAnAccount')}
        </Link>
      </p>
    </section>
  )
}
