import { useEffect, useState } from 'react'

import { ApiError } from '../../api/client'
import { useLanguage } from '../i18n/useLanguage'
import { FarmerMandiPriceHelper } from '../pricing/FarmerMandiPriceHelper'
import {
  createFarmerListing,
  listFarmerListings,
  listProducts,
  pauseFarmerListing,
  resumeFarmerListing,
  updateFarmerListing,
} from './api'
import {
  AVAILABILITY_LABELS,
  formatMinorAsMajorInput,
  formatMoneyMinor,
  MODERATION_LABELS,
  parseMajorToMinor,
  PRODUCE_UNITS,
} from './format'
import type { FarmerListing, ProduceUnit, Product } from './types'

interface ListingFormState {
  productId: string
  title: string
  description: string
  priceMajor: string
  unit: ProduceUnit
  availableQuantity: string
  qualityGrade: string
  harvestDate: string
  locationLabel: string
  availabilityStatus: 'draft' | 'available'
}

const EMPTY_FORM: ListingFormState = {
  productId: '',
  title: '',
  description: '',
  priceMajor: '',
  unit: 'kg',
  availableQuantity: '',
  qualityGrade: '',
  harvestDate: '',
  locationLabel: '',
  availabilityStatus: 'available',
}

export function FarmerListingsSection() {
  const { t, translateProduct, translateUnit } = useLanguage()
  const [products, setProducts] = useState<Product[]>([])
  const [listings, setListings] = useState<FarmerListing[]>([])
  const [nextCursor, setNextCursor] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)

  const [formOpen, setFormOpen] = useState(false)
  const [editingId, setEditingId] = useState<string | null>(null)
  const [form, setForm] = useState<ListingFormState>(EMPTY_FORM)
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [busyListingId, setBusyListingId] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    void Promise.all([listProducts(), listFarmerListings({ limit: 20 })])
      .then(([productsRes, listingsRes]) => {
        if (!active) return
        setProducts(productsRes.items)
        setListings(listingsRes.items)
        setNextCursor(listingsRes.next_cursor)
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof ApiError ? err.message : 'Unable to load your produce listings.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [])

  function openCreateForm() {
    const firstProduct = products[0]
    setEditingId(null)
    setForm({
      ...EMPTY_FORM,
      productId: firstProduct?.id ?? '',
      unit: firstProduct?.default_unit ?? 'kg',
    })
    setFormError(null)
    setStatusMessage(null)
    setFormOpen(true)
  }

  function openEditForm(listing: FarmerListing) {
    setEditingId(listing.id)
    setForm({
      productId: listing.product_id,
      title: listing.title,
      description: listing.description ?? '',
      priceMajor: formatMinorAsMajorInput(listing.price_minor),
      unit: listing.unit,
      availableQuantity: listing.available_quantity,
      qualityGrade: listing.quality_grade ?? '',
      harvestDate: listing.harvest_date ?? '',
      locationLabel: listing.location_label,
      availabilityStatus: listing.availability_status === 'draft' ? 'draft' : 'available',
    })
    setFormError(null)
    setStatusMessage(null)
    setFormOpen(true)
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    setStatusMessage(null)

    const priceMinor = parseMajorToMinor(form.priceMajor)
    if (priceMinor === null) {
      setFormError('Enter a valid positive price in INR (up to 2 decimal places).')
      return
    }

    const qtyNumber = Number(form.availableQuantity)
    if (!Number.isFinite(qtyNumber) || qtyNumber < 0) {
      setFormError('Available quantity must be 0 or greater.')
      return
    }

    setSubmitting(true)
    try {
      if (editingId) {
        const updated = await updateFarmerListing(editingId, {
          title: form.title,
          description: form.description || null,
          price_minor: priceMinor,
          unit: form.unit,
          available_quantity: form.availableQuantity,
          quality_grade: form.qualityGrade || null,
          harvest_date: form.harvestDate || null,
          location_label: form.locationLabel,
        })
        setListings((prev) => prev.map((item) => (item.id === updated.id ? updated : item)))
        setStatusMessage(`Updated "${updated.title}".`)
      } else {
        if (!form.productId) {
          setFormError('Select a produce item from the catalog.')
          setSubmitting(false)
          return
        }
        const created = await createFarmerListing({
          product_id: form.productId,
          title: form.title,
          description: form.description || null,
          price_minor: priceMinor,
          currency: 'INR',
          unit: form.unit,
          available_quantity: form.availableQuantity,
          quality_grade: form.qualityGrade || null,
          harvest_date: form.harvestDate || null,
          location_label: form.locationLabel,
          availability_status: form.availabilityStatus,
        })
        setListings((prev) => [created, ...prev])
        setStatusMessage(
          `Created "${created.title}". It is currently pending admin review before appearing to consumers.`,
        )
      }
      setFormOpen(false)
      setEditingId(null)
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : 'Unable to save listing.')
    } finally {
      setSubmitting(false)
    }
  }

  async function handlePauseToggle(listing: FarmerListing) {
    setBusyListingId(listing.id)
    setError(null)
    setStatusMessage(null)
    try {
      const updated =
        listing.availability_status === 'paused'
          ? await resumeFarmerListing(listing.id)
          : await pauseFarmerListing(listing.id)
      setListings((prev) => prev.map((item) => (item.id === updated.id ? updated : item)))
      setStatusMessage(
        updated.availability_status === 'paused'
          ? `Paused "${updated.title}".`
          : `Resumed "${updated.title}".`,
      )
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to change listing status.')
    } finally {
      setBusyListingId(null)
    }
  }

  async function handleArchive(listing: FarmerListing) {
    setBusyListingId(listing.id)
    setError(null)
    setStatusMessage(null)
    try {
      const updated = await updateFarmerListing(listing.id, { availability_status: 'archived' })
      setListings((prev) => prev.map((item) => (item.id === updated.id ? updated : item)))
      setStatusMessage(`Archived "${updated.title}".`)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to archive listing.')
    } finally {
      setBusyListingId(null)
    }
  }

  async function handleLoadMore() {
    if (!nextCursor) return
    setLoadingMore(true)
    setError(null)
    try {
      const res = await listFarmerListings({ limit: 20, cursor: nextCursor })
      setListings((prev) => [...prev, ...res.items])
      setNextCursor(res.next_cursor)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to load more listings.')
    } finally {
      setLoadingMore(false)
    }
  }

  return (
    <section aria-labelledby="farmer-listings-heading" className="rounded-lg border border-line bg-card p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 id="farmer-listings-heading" className="text-lg font-semibold">
            {t('listings.farmerHeading')}
          </h3>
          <p className="mt-1 text-sm text-muted">{t('listings.farmerSubtitle')}</p>
        </div>
        <button
          type="button"
          onClick={openCreateForm}
          className="rounded-md bg-field px-3.5 py-2 text-sm font-semibold text-white hover:bg-field-dark"
        >
          {t('listings.newListing')}
        </button>
      </div>

      {statusMessage ? (
        <p role="status" className="mt-4 rounded-md border border-field/30 bg-field/10 px-3 py-2 text-sm text-field-dark">
          {statusMessage}
        </p>
      ) : null}

      {error ? (
        <p role="alert" className="mt-4 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-900">
          {error}
        </p>
      ) : null}

      {formOpen ? (
        <form
          onSubmit={handleSubmit}
          className="mt-5 rounded-lg border border-line bg-paper p-5"
          aria-label={editingId ? 'Edit produce listing' : 'Create produce listing'}
        >
          <div className="flex items-center justify-between">
            <h4 className="text-base font-semibold">
              {editingId ? t('listings.editTitle') : t('listings.createTitle')}
            </h4>
            <button
              type="button"
              onClick={() => {
                setFormOpen(false)
                setEditingId(null)
              }}
              className="text-sm font-medium text-muted hover:text-ink"
            >
              {t('listings.cancel')}
            </button>
          </div>

          {formError ? (
            <p role="alert" className="mt-3 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-900">
              {formError}
            </p>
          ) : null}

          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            {!editingId ? (
              <div>
                <label htmlFor="listing-product" className="block text-sm font-medium text-ink">
                  {t('listings.produceItem')}
                </label>
                <select
                  id="listing-product"
                  required
                  value={form.productId}
                  onChange={(e) => {
                    const selected = products.find((p) => p.id === e.target.value)
                    setForm((prev) => ({
                      ...prev,
                      productId: e.target.value,
                      unit: selected?.default_unit ?? prev.unit,
                    }))
                  }}
                  className="mt-1 w-full rounded-md border border-line bg-card px-3 py-2 text-sm"
                >
                  <option value="" disabled>
                    {t('listings.selectProduce')}
                  </option>
                  {products.map((product) => (
                    <option key={product.id} value={product.id}>
                      {translateProduct(product.slug, product.name)} ({product.category})
                    </option>
                  ))}
                </select>
              </div>
            ) : null}

            <div>
              <label htmlFor="listing-title" className="block text-sm font-medium text-ink">
                {t('listings.title')}
              </label>
              <input
                id="listing-title"
                type="text"
                required
                minLength={3}
                maxLength={160}
                value={form.title}
                onChange={(e) => setForm((prev) => ({ ...prev, title: e.target.value }))}
                placeholder="e.g. Fresh Belagavi Roma Tomatoes"
                className="mt-1 w-full rounded-md border border-line bg-card px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="listing-price" className="block text-sm font-medium text-ink">
                {t('listings.price')}
              </label>
              <input
                id="listing-price"
                type="text"
                inputMode="decimal"
                required
                value={form.priceMajor}
                onChange={(e) => setForm((prev) => ({ ...prev, priceMajor: e.target.value }))}
                placeholder="e.g. 42.50"
                className="mt-1 w-full rounded-md border border-line bg-card px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="listing-unit" className="block text-sm font-medium text-ink">
                {t('listings.unit')}
              </label>
              <select
                id="listing-unit"
                value={form.unit}
                onChange={(e) =>
                  setForm((prev) => ({ ...prev, unit: e.target.value as ProduceUnit }))
                }
                className="mt-1 w-full rounded-md border border-line bg-card px-3 py-2 text-sm"
              >
                {PRODUCE_UNITS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {translateUnit(option.value)}
                  </option>
                ))}
              </select>
            </div>

            {form.productId ? (
              <FarmerMandiPriceHelper
                productId={form.productId}
                unit={form.unit}
                onApplyPrice={(major) => setForm((prev) => ({ ...prev, priceMajor: major }))}
              />
            ) : null}

            <div>
              <label htmlFor="listing-qty" className="block text-sm font-medium text-ink">
                Available quantity
              </label>
              <input
                id="listing-qty"
                type="number"
                step="0.001"
                min="0"
                required
                value={form.availableQuantity}
                onChange={(e) =>
                  setForm((prev) => ({ ...prev, availableQuantity: e.target.value }))
                }
                placeholder="e.g. 25"
                className="mt-1 w-full rounded-md border border-line bg-card px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="listing-location" className="block text-sm font-medium text-ink">
                General location (city / district)
              </label>
              <input
                id="listing-location"
                type="text"
                required
                minLength={2}
                maxLength={160}
                value={form.locationLabel}
                onChange={(e) => setForm((prev) => ({ ...prev, locationLabel: e.target.value }))}
                placeholder="e.g. Belagavi, Karnataka"
                className="mt-1 w-full rounded-md border border-line bg-card px-3 py-2 text-sm"
              />
              <p className="mt-1 text-xs text-muted">
                Shown publicly to consumers — do not enter exact street address or farm coordinates.
              </p>
            </div>

            <div>
              <label htmlFor="listing-grade" className="block text-sm font-medium text-ink">
                Quality grade (optional)
              </label>
              <input
                id="listing-grade"
                type="text"
                maxLength={48}
                value={form.qualityGrade}
                onChange={(e) => setForm((prev) => ({ ...prev, qualityGrade: e.target.value }))}
                placeholder="e.g. Grade A, Farm Fresh"
                className="mt-1 w-full rounded-md border border-line bg-card px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="listing-harvest" className="block text-sm font-medium text-ink">
                Harvest date (optional)
              </label>
              <input
                id="listing-harvest"
                type="date"
                value={form.harvestDate}
                onChange={(e) => setForm((prev) => ({ ...prev, harvestDate: e.target.value }))}
                className="mt-1 w-full rounded-md border border-line bg-card px-3 py-2 text-sm"
              />
            </div>

            <div className="sm:col-span-2">
              <label htmlFor="listing-description" className="block text-sm font-medium text-ink">
                Description (optional)
              </label>
              <textarea
                id="listing-description"
                rows={3}
                maxLength={2000}
                value={form.description}
                onChange={(e) => setForm((prev) => ({ ...prev, description: e.target.value }))}
                placeholder="Share harvest notes, variety, or handling details."
                className="mt-1 w-full rounded-md border border-line bg-card px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="mt-4 flex justify-end gap-2">
            <button
              type="button"
              onClick={() => {
                setFormOpen(false)
                setEditingId(null)
              }}
              className="rounded-md border border-line bg-card px-3.5 py-2 text-sm font-medium text-ink hover:bg-line/40"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-md bg-field px-4 py-2 text-sm font-semibold text-white hover:bg-field-dark disabled:opacity-60"
            >
              {submitting ? 'Saving...' : editingId ? 'Save changes' : 'Create listing'}
            </button>
          </div>
        </form>
      ) : null}

      <div className="mt-5">
        {loading ? (
          <p className="text-sm text-muted">Loading your produce listings...</p>
        ) : listings.length === 0 ? (
          <div className="rounded-md border border-dashed border-line bg-paper p-6 text-center">
            <p className="text-sm font-medium text-ink">You have not created any listings yet.</p>
            <p className="mt-1 text-xs text-muted">
              Click &ldquo;New listing&rdquo; above to add produce with its unit, price, and
              available quantity.
            </p>
          </div>
        ) : (
          <div className="flex flex-col gap-3">
            {listings.map((listing) => {
              const avail = AVAILABILITY_LABELS[listing.availability_status]
              const mod = MODERATION_LABELS[listing.moderation_status]
              const isArchived = listing.availability_status === 'archived'
              const canPauseOrResume =
                listing.availability_status === 'available' ||
                listing.availability_status === 'paused' ||
                listing.availability_status === 'draft'
              const isBusy = busyListingId === listing.id

              return (
                <article
                  key={listing.id}
                  className="rounded-lg border border-line bg-paper p-4"
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className="text-xs font-medium text-muted">
                        {listing.product_category} · {listing.product_name}
                      </p>
                      <h4 className="mt-0.5 text-base font-semibold text-ink">{listing.title}</h4>
                      <p className="mt-1 text-sm font-medium text-ink">
                        {formatMoneyMinor(listing.price_minor, listing.currency)} / {listing.unit}
                        <span className="ml-3 font-normal text-muted">
                          Available: {listing.available_quantity} {listing.unit}
                        </span>
                      </p>
                      <p className="mt-1 text-xs text-muted">
                        Location: {listing.location_label}
                        {listing.quality_grade ? ` · Grade: ${listing.quality_grade}` : ''}
                        {listing.harvest_date ? ` · Harvested: ${listing.harvest_date}` : ''}
                      </p>
                      {listing.moderation_reason ? (
                        <p className="mt-2 rounded bg-red-50 px-2.5 py-1.5 text-xs text-red-900">
                          Moderation note: {listing.moderation_reason}
                        </p>
                      ) : null}
                    </div>

                    <div className="flex flex-col items-end gap-2">
                      <div className="flex flex-wrap justify-end gap-1.5">
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${avail.className}`}
                        >
                          {avail.label}
                        </span>
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${mod.className}`}
                        >
                          {mod.label}
                        </span>
                      </div>

                      {!isArchived ? (
                        <div className="flex flex-wrap gap-2">
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => openEditForm(listing)}
                            className="rounded-md border border-line bg-card px-2.5 py-1 text-xs font-medium text-ink hover:bg-line/40 disabled:opacity-60"
                          >
                            Edit
                          </button>
                          {canPauseOrResume ? (
                            <button
                              type="button"
                              disabled={isBusy}
                              onClick={() => void handlePauseToggle(listing)}
                              className="rounded-md border border-line bg-card px-2.5 py-1 text-xs font-medium text-ink hover:bg-line/40 disabled:opacity-60"
                            >
                              {listing.availability_status === 'paused' ? 'Resume' : 'Pause'}
                            </button>
                          ) : null}
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => void handleArchive(listing)}
                            className="rounded-md border border-red-200 bg-card px-2.5 py-1 text-xs font-medium text-red-800 hover:bg-red-50 disabled:opacity-60"
                          >
                            Archive
                          </button>
                        </div>
                      ) : null}
                    </div>
                  </div>
                </article>
              )
            })}

            {nextCursor ? (
              <div className="pt-2 text-center">
                <button
                  type="button"
                  disabled={loadingMore}
                  onClick={() => void handleLoadMore()}
                  className="rounded-md border border-line bg-card px-4 py-2 text-sm font-medium text-ink hover:bg-line/40 disabled:opacity-60"
                >
                  {loadingMore ? 'Loading...' : 'Load more listings'}
                </button>
              </div>
            ) : null}
          </div>
        )}
      </div>
    </section>
  )
}
