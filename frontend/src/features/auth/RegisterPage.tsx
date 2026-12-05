import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { ApiError } from '../../api/client'
import { useLanguage } from '../i18n/useLanguage'
import { getHomePathForRole } from './roleHome'
import { useAuth } from './useAuth'
import type { SelfRegisterRole } from './types'

export function RegisterPage() {
  const { register } = useAuth()
  const { t, translateRole } = useLanguage()
  const navigate = useNavigate()

  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState<SelfRegisterRole>('farmer')
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setErrorMessage(null)

    if (fullName.trim().length < 2) {
      setErrorMessage('Full name must be at least 2 characters.')
      return
    }
    if (!email.trim()) {
      setErrorMessage('Enter a valid email address.')
      return
    }
    if (password.length < 8) {
      setErrorMessage('Password must be at least 8 characters.')
      return
    }

    setSubmitting(true)
    try {
      const registeredUser = await register({
        full_name: fullName.trim(),
        email: email.trim(),
        password,
        role,
      })
      navigate(getHomePathForRole(registeredUser.role), { replace: true })
    } catch (error) {
      if (error instanceof ApiError) {
        const detailMsg = error.details[0]?.message
        setErrorMessage(detailMsg ? `${error.message} ${detailMsg}` : error.message)
      } else {
        setErrorMessage('Could not create your account right now. Please try again.')
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section
      aria-labelledby="register-heading"
      className="mx-auto w-full max-w-md rounded-2xl border border-line bg-card p-7 shadow-sm"
    >
      <h2 id="register-heading" className="text-2xl font-bold tracking-tight text-ink">
        {t('auth.registerHeading')}
      </h2>
      <p className="mt-1 text-sm text-muted">{t('auth.registerSubtitle')}</p>

      {errorMessage ? (
        <div
          role="alert"
          className="mt-4 rounded-xl border border-clay/40 bg-clay/10 px-3.5 py-2.5 text-sm text-clay"
        >
          {errorMessage}
        </div>
      ) : null}

      <form onSubmit={handleSubmit} className="mt-5 flex flex-col gap-4" noValidate>
        <fieldset>
          <legend className="text-sm font-medium text-ink">{t('auth.accountRole')}</legend>
          <div className="mt-2 grid grid-cols-2 gap-3">
            {(['farmer', 'consumer'] as const).map((option) => (
              <label
                key={option}
                className={`flex cursor-pointer items-center gap-2 rounded-xl border px-3.5 py-2.5 text-sm font-semibold transition ${
                  role === option
                    ? 'border-field bg-field/12 text-field-ink'
                    : 'border-line bg-paper text-ink hover:bg-surface'
                }`}
              >
                <input
                  type="radio"
                  name="role"
                  value={option}
                  checked={role === option}
                  onChange={() => setRole(option)}
                />
                {translateRole(option)}
              </label>
            ))}
          </div>
        </fieldset>

        <div>
          <label htmlFor="register-name" className="block text-sm font-medium text-ink">
            {t('auth.fullName')}
          </label>
          <input
            id="register-name"
            type="text"
            autoComplete="name"
            required
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className="mt-1 w-full rounded-xl border border-line bg-paper px-3.5 py-2.5 text-sm text-ink transition focus:border-field"
          />
        </div>

        <div>
          <label htmlFor="register-email" className="block text-sm font-medium text-ink">
            {t('auth.email')}
          </label>
          <input
            id="register-email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="mt-1 w-full rounded-xl border border-line bg-paper px-3.5 py-2.5 text-sm text-ink transition focus:border-field"
          />
        </div>

        <div>
          <label htmlFor="register-password" className="block text-sm font-medium text-ink">
            {t('auth.password')}
          </label>
          <input
            id="register-password"
            type="password"
            autoComplete="new-password"
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="mt-1 w-full rounded-xl border border-line bg-paper px-3.5 py-2.5 text-sm text-ink transition focus:border-field"
          />
          <p className="mt-1 text-xs text-muted">{t('auth.passwordHint')}</p>
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="mt-1 cursor-pointer rounded-xl bg-field px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-field-dark disabled:cursor-not-allowed disabled:opacity-60"
        >
          {submitting ? t('auth.creatingAccount') : t('status.createAccount')}
        </button>
      </form>

      <p className="mt-5 text-sm text-muted">
        {t('auth.alreadyHaveAccount')}{' '}
        <Link to="/login" className="font-semibold text-field-ink underline">
          {t('nav.signIn')}
        </Link>
      </p>
    </section>
  )
}
