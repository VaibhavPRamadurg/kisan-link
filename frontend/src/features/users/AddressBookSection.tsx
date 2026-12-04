import { useEffect, useState, type FormEvent } from 'react'

import { ApiError } from '../../api/client'
import { LocationPickerMap } from '../maps/LocationPickerMap'
import { createMyAddress, deleteMyAddress, fetchMyAddresses, updateMyAddress } from './api'
import type { Address } from './types'

interface AddressFormState {
  label: string
  line1: string
  line2: string
  city: string
  district: string
  state: string
  postal_code: string
  latitude: string
  longitude: string
  is_default: boolean
}

const EMPTY_FORM: AddressFormState = {
  label: '',
  line1: '',
  line2: '',
  city: '',
  district: '',
  state: '',
  postal_code: '',
  latitude: '',
  longitude: '',
  is_default: false,
}

export function AddressBookSection() {
  const [addresses, setAddresses] = useState<Address[]>([])
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)

  const [form, setForm] = useState<AddressFormState>(EMPTY_FORM)
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    fetchMyAddresses(controller.signal)
      .then((rows) => {
        setAddresses(rows)
        setLoading(false)
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === 'AbortError') return
        setLoadError(error instanceof ApiError ? error.message : 'Could not load addresses.')
        setLoading(false)
      })
    return () => controller.abort()
  }, [])

  async function handleAdd(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    setStatusMessage(null)

    const hasLat = form.latitude.trim().length > 0
    const hasLng = form.longitude.trim().length > 0
    if (hasLat !== hasLng) {
      setFormError('Enter both latitude and longitude, or leave both blank.')
      return
    }

    setSaving(true)
    try {
      const created = await createMyAddress({
        label: form.label.trim(),
        line1: form.line1.trim(),
        line2: form.line2.trim() || null,
        city: form.city.trim(),
        district: form.district.trim(),
        state: form.state.trim(),
        postal_code: form.postal_code.trim(),
        latitude: hasLat ? form.latitude.trim() : null,
        longitude: hasLng ? form.longitude.trim() : null,
        is_default: form.is_default,
      })
      setAddresses((prev) => {
        const updated = created.is_default
          ? prev.map((item) => ({ ...item, is_default: false }))
          : prev
        return [created, ...updated]
      })
      setForm(EMPTY_FORM)
      setStatusMessage('Address saved.')
    } catch (error) {
      if (error instanceof ApiError) {
        const detail = error.details[0]?.message
        setFormError(detail ? `${error.message} ${detail}` : error.message)
      } else {
        setFormError('Could not save address right now.')
      }
    } finally {
      setSaving(false)
    }
  }

  async function handleSetDefault(id: string) {
    setFormError(null)
    try {
      const updated = await updateMyAddress(id, { is_default: true })
      setAddresses((prev) =>
        prev
          .map((item) => (item.id === updated.id ? updated : { ...item, is_default: false }))
          .sort((a, b) => Number(b.is_default) - Number(a.is_default)),
      )
    } catch (error) {
      setFormError(error instanceof ApiError ? error.message : 'Could not update default address.')
    }
  }

  async function handleDelete(id: string) {
    setFormError(null)
    try {
      await deleteMyAddress(id)
      setAddresses((prev) => prev.filter((item) => item.id !== id))
    } catch (error) {
      setFormError(error instanceof ApiError ? error.message : 'Could not delete address.')
    }
  }

  return (
    <section aria-labelledby="addresses-heading" className="rounded-lg border border-line bg-card p-6">
      <h3 id="addresses-heading" className="text-xl font-semibold tracking-tight">
        Saved addresses
      </h3>
      <p className="mt-1 text-sm text-muted">
        Used for farm pickup or consumer delivery. Optional map coordinates support admin
        shared-delivery coordination — exact farm coordinates are never exposed publicly to
        consumers.
      </p>

      {loading ? (
        <p className="mt-4 text-sm text-muted">Loading addresses...</p>
      ) : loadError ? (
        <p role="alert" className="mt-4 text-sm text-clay">
          {loadError}
        </p>
      ) : addresses.length === 0 ? (
        <p className="mt-4 rounded-md bg-paper px-3 py-2 text-sm text-muted">
          No addresses saved yet. Add one below.
        </p>
      ) : (
        <ul className="mt-4 flex flex-col gap-3">
          {addresses.map((addr) => (
            <li
              key={addr.id}
              className="flex flex-wrap items-start justify-between gap-3 rounded-md border border-line bg-paper p-3.5 text-sm"
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-ink">{addr.label}</span>
                  {addr.is_default ? (
                    <span className="rounded bg-field/15 px-2 py-0.5 text-xs font-semibold text-field-dark">
                      Default
                    </span>
                  ) : null}
                </div>
                <p className="mt-1 text-ink">
                  {addr.line1}
                  {addr.line2 ? `, ${addr.line2}` : ''}
                </p>
                <p className="text-muted">
                  {addr.city}, {addr.district}, {addr.state} — {addr.postal_code}
                </p>
                {addr.latitude && addr.longitude ? (
                  <p className="mt-1 text-xs text-muted">
                    Coordinates: {addr.latitude}, {addr.longitude}
                  </p>
                ) : null}
              </div>
              <div className="flex gap-2">
                {!addr.is_default ? (
                  <button
                    type="button"
                    onClick={() => void handleSetDefault(addr.id)}
                    className="rounded-md border border-line bg-card px-2.5 py-1 text-xs font-medium text-ink hover:bg-line/30"
                  >
                    Make default
                  </button>
                ) : null}
                <button
                  type="button"
                  onClick={() => void handleDelete(addr.id)}
                  className="rounded-md border border-clay/40 bg-card px-2.5 py-1 text-xs font-medium text-clay hover:bg-clay/10"
                >
                  Delete
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}

      <form onSubmit={handleAdd} className="mt-6 border-t border-line pt-5" noValidate>
        <h4 className="text-base font-semibold">Add an address</h4>

        {formError ? (
          <div
            role="alert"
            className="mt-3 rounded-md border border-clay/40 bg-clay/10 px-3 py-2 text-sm text-clay"
          >
            {formError}
          </div>
        ) : null}
        {statusMessage ? (
          <div
            role="status"
            className="mt-3 rounded-md border border-field/30 bg-field/10 px-3 py-2 text-sm text-field-dark"
          >
            {statusMessage}
          </div>
        ) : null}

        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="addr-label" className="block text-sm font-medium">
              Label
            </label>
            <input
              id="addr-label"
              type="text"
              required
              placeholder="e.g. Main Farm or Home"
              value={form.label}
              onChange={(e) => setForm({ ...form, label: e.target.value })}
              className="mt-1 w-full rounded-md border border-line bg-paper px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label htmlFor="addr-postal" className="block text-sm font-medium">
              Postal code
            </label>
            <input
              id="addr-postal"
              type="text"
              required
              value={form.postal_code}
              onChange={(e) => setForm({ ...form, postal_code: e.target.value })}
              className="mt-1 w-full rounded-md border border-line bg-paper px-3 py-2 text-sm"
            />
          </div>

          <div className="sm:col-span-2">
            <label htmlFor="addr-line1" className="block text-sm font-medium">
              Address line 1
            </label>
            <input
              id="addr-line1"
              type="text"
              required
              value={form.line1}
              onChange={(e) => setForm({ ...form, line1: e.target.value })}
              className="mt-1 w-full rounded-md border border-line bg-paper px-3 py-2 text-sm"
            />
          </div>

          <div className="sm:col-span-2">
            <label htmlFor="addr-line2" className="block text-sm font-medium">
              Address line 2 (optional)
            </label>
            <input
              id="addr-line2"
              type="text"
              value={form.line2}
              onChange={(e) => setForm({ ...form, line2: e.target.value })}
              className="mt-1 w-full rounded-md border border-line bg-paper px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label htmlFor="addr-city" className="block text-sm font-medium">
              City / Village
            </label>
            <input
              id="addr-city"
              type="text"
              required
              value={form.city}
              onChange={(e) => setForm({ ...form, city: e.target.value })}
              className="mt-1 w-full rounded-md border border-line bg-paper px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label htmlFor="addr-district" className="block text-sm font-medium">
              District
            </label>
            <input
              id="addr-district"
              type="text"
              required
              value={form.district}
              onChange={(e) => setForm({ ...form, district: e.target.value })}
              className="mt-1 w-full rounded-md border border-line bg-paper px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label htmlFor="addr-state" className="block text-sm font-medium">
              State
            </label>
            <input
              id="addr-state"
              type="text"
              required
              value={form.state}
              onChange={(e) => setForm({ ...form, state: e.target.value })}
              className="mt-1 w-full rounded-md border border-line bg-paper px-3 py-2 text-sm"
            />
          </div>

          <div className="flex items-end">
            <label className="flex cursor-pointer items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={form.is_default}
                onChange={(e) => setForm({ ...form, is_default: e.target.checked })}
              />
              Set as default address
            </label>
          </div>

          <div className="sm:col-span-2">
            <LocationPickerMap
              latitude={form.latitude}
              longitude={form.longitude}
              onSelect={(lat, lng) =>
                setForm((prev) => ({ ...prev, latitude: lat, longitude: lng }))
              }
              onClear={() => setForm((prev) => ({ ...prev, latitude: '', longitude: '' }))}
            />
          </div>

          <div>
            <label htmlFor="addr-lat" className="block text-sm font-medium">
              Latitude (optional)
            </label>
            <input
              id="addr-lat"
              type="text"
              inputMode="decimal"
              placeholder="e.g. 15.849700"
              value={form.latitude}
              onChange={(e) => setForm({ ...form, latitude: e.target.value })}
              className="mt-1 w-full rounded-md border border-line bg-paper px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label htmlFor="addr-lng" className="block text-sm font-medium">
              Longitude (optional)
            </label>
            <input
              id="addr-lng"
              type="text"
              inputMode="decimal"
              placeholder="e.g. 74.497700"
              value={form.longitude}
              onChange={(e) => setForm({ ...form, longitude: e.target.value })}
              className="mt-1 w-full rounded-md border border-line bg-paper px-3 py-2 text-sm"
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={saving}
          className="mt-4 rounded-md bg-field px-4 py-2 text-sm font-semibold text-white hover:bg-field-dark disabled:opacity-60"
        >
          {saving ? 'Saving address...' : 'Add address'}
        </button>
      </form>
    </section>
  )
}
