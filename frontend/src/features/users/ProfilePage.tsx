import { useEffect, useState, type FormEvent } from 'react'

import { ApiError } from '../../api/client'
import { useAuth } from '../auth/useAuth'
import { useLanguage } from '../i18n/useLanguage'
import { AddressBookSection } from './AddressBookSection'
import { fetchMyProfile, updateMyProfile } from './api'

export function ProfilePage() {
  const { user } = useAuth()
  const { t } = useLanguage()

  const [fullName, setFullName] = useState('')
  const [phone, setPhone] = useState('')
  const [farmName, setFarmName] = useState('')
  const [bio, setBio] = useState('')

  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [savedNotice, setSavedNotice] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    fetchMyProfile(controller.signal)
      .then((profile) => {
        setFullName(profile.full_name)
        setPhone(profile.phone ?? '')
        setFarmName(profile.farm_name ?? '')
        setBio(profile.bio ?? '')
        setLoading(false)
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === 'AbortError') return
        setLoadError(error instanceof ApiError ? error.message : 'Could not load profile.')
        setLoading(false)
      })
    return () => controller.abort()
  }, [])

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaveError(null)
    setSavedNotice(null)

    if (fullName.trim().length < 2) {
      setSaveError('Full name must be at least 2 characters.')
      return
    }

    setSaving(true)
    try {
      const updated = await updateMyProfile({
        full_name: fullName.trim(),
        phone: phone.trim() || null,
        farm_name: farmName.trim() || null,
        bio: bio.trim() || null,
      })
      setFullName(updated.full_name)
      setPhone(updated.phone ?? '')
      setFarmName(updated.farm_name ?? '')
      setBio(updated.bio ?? '')
      setSavedNotice('Profile saved.')
    } catch (error) {
      setSaveError(error instanceof ApiError ? error.message : 'Could not save profile.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <section aria-labelledby="profile-heading" className="rounded-lg border border-line bg-card p-6">
        <h2 id="profile-heading" className="text-2xl font-semibold tracking-tight">
          {t('profile.heading')}
        </h2>
        <p className="mt-1 text-sm text-muted">{t('profile.subtitle')}</p>

        {loading ? (
          <p className="mt-4 text-sm text-muted">{t('profile.loading')}</p>
        ) : loadError ? (
          <p role="alert" className="mt-4 text-sm text-clay">
            {loadError}
          </p>
        ) : (
          <form onSubmit={handleSubmit} className="mt-5 flex flex-col gap-4" noValidate>
            {saveError ? (
              <div
                role="alert"
                className="rounded-md border border-clay/40 bg-clay/10 px-3 py-2 text-sm text-clay"
              >
                {saveError}
              </div>
            ) : null}
            {savedNotice ? (
              <div
                role="status"
                className="rounded-md border border-field/30 bg-field/10 px-3 py-2 text-sm text-field-dark"
              >
                {savedNotice}
              </div>
            ) : null}

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="profile-name" className="block text-sm font-medium">
                  {t('auth.fullName')}
                </label>
                <input
                  id="profile-name"
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="mt-1 w-full rounded-md border border-line bg-paper px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label htmlFor="profile-phone" className="block text-sm font-medium">
                  {t('profile.phone')}
                </label>
                <input
                  id="profile-phone"
                  type="tel"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  className="mt-1 w-full rounded-md border border-line bg-paper px-3 py-2 text-sm"
                />
              </div>
            </div>

            {user?.role === 'farmer' ? (
              <div>
                <label htmlFor="profile-farm" className="block text-sm font-medium">
                  {t('profile.farmName')}
                </label>
                <input
                  id="profile-farm"
                  type="text"
                  value={farmName}
                  onChange={(e) => setFarmName(e.target.value)}
                  className="mt-1 w-full rounded-md border border-line bg-paper px-3 py-2 text-sm"
                />
              </div>
            ) : null}

            <div>
              <label htmlFor="profile-bio" className="block text-sm font-medium">
                {t('profile.bio')}
              </label>
              <textarea
                id="profile-bio"
                rows={3}
                value={bio}
                onChange={(e) => setBio(e.target.value)}
                className="mt-1 w-full rounded-md border border-line bg-paper px-3 py-2 text-sm"
              />
            </div>

            <div>
              <button
                type="submit"
                disabled={saving}
                className="rounded-md bg-field px-4 py-2 text-sm font-semibold text-white hover:bg-field-dark disabled:opacity-60"
              >
                {saving ? t('profile.saving') : t('profile.save')}
              </button>
            </div>
          </form>
        )}
      </section>

      <AddressBookSection />
    </div>
  )
}
