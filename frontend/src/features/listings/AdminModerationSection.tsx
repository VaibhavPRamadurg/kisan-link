import { useEffect, useState } from 'react'

import { ApiError } from '../../api/client'
import { useLanguage } from '../i18n/useLanguage'
import { listAdminListings, moderateAdminListing } from './api'
import { AVAILABILITY_LABELS, formatMoneyMinor, MODERATION_LABELS } from './format'
import type { AdminListing, AdminModerationAction, ListingModerationStatus } from './types'

export function AdminModerationSection() {
  const { t } = useLanguage()
  const [filterStatus, setFilterStatus] = useState<ListingModerationStatus | ''>('pending_review')
  const [listings, setListings] = useState<AdminListing[]>([])
  const [nextCursor, setNextCursor] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [reasons, setReasons] = useState<Record<string, string>>({})

  useEffect(() => {
    let active = true
    void listAdminListings({
      limit: 20,
      moderation_status: filterStatus || undefined,
    })
      .then((res) => {
        if (!active) return
        setListings(res.items)
        setNextCursor(res.next_cursor)
        setError(null)
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof ApiError ? err.message : 'Unable to load moderation queue.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [filterStatus])

  async function handleModerate(listing: AdminListing, action: AdminModerationAction) {
    setError(null)
    setStatusMessage(null)

    const reason = (reasons[listing.id] ?? '').trim()
    if ((action === 'reject' || action === 'pause_by_admin') && !reason) {
      setError('Enter a moderation reason before rejecting or pausing a listing.')
      return
    }

    setBusyId(listing.id)
    try {
      const updated = await moderateAdminListing(listing.id, action, reason || undefined)
      setListings((prev) =>
        filterStatus && updated.moderation_status !== filterStatus
          ? prev.filter((item) => item.id !== updated.id)
          : prev.map((item) => (item.id === updated.id ? updated : item)),
      )
      setStatusMessage(
        `Listing "${updated.title}" updated to ${MODERATION_LABELS[updated.moderation_status].label}.`,
      )
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to apply moderation action.')
    } finally {
      setBusyId(null)
    }
  }

  async function handleLoadMore() {
    if (!nextCursor) return
    setLoadingMore(true)
    setError(null)
    try {
      const res = await listAdminListings({
        limit: 20,
        cursor: nextCursor,
        moderation_status: filterStatus || undefined,
      })
      setListings((prev) => [...prev, ...res.items])
      setNextCursor(res.next_cursor)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to load more listings.')
    } finally {
      setLoadingMore(false)
    }
  }

  return (
    <section
      aria-labelledby="admin-moderation-heading"
      className="rounded-lg border border-line bg-card p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 id="admin-moderation-heading" className="text-lg font-semibold">
            {t('admin.modHeading')}
          </h3>
          <p className="mt-1 text-sm text-muted">
            Every approval, rejection, or admin pause is recorded in the audit log. A reason is
            required to reject or pause a listing.
          </p>
        </div>

        <div>
          <label htmlFor="admin-mod-filter" className="sr-only">
            Filter by moderation status
          </label>
          <select
            id="admin-mod-filter"
            value={filterStatus}
            onChange={(e) => {
              setLoading(true)
              setFilterStatus(e.target.value as ListingModerationStatus | '')
            }}
            className="rounded-md border border-line bg-paper px-3 py-2 text-sm"
          >
            <option value="pending_review">Pending review</option>
            <option value="approved">Approved</option>
            <option value="rejected">Rejected</option>
            <option value="paused_by_admin">Paused by admin</option>
            <option value="">All statuses</option>
          </select>
        </div>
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

      <div className="mt-5">
        {loading ? (
          <p className="text-sm text-muted">Loading moderation queue...</p>
        ) : listings.length === 0 ? (
          <div className="rounded-md border border-dashed border-line bg-paper p-6 text-center">
            <p className="text-sm font-medium text-ink">No listings in this moderation queue.</p>
          </div>
        ) : (
          <div className="flex flex-col gap-3">
            {listings.map((listing) => {
              const avail = AVAILABILITY_LABELS[listing.availability_status]
              const mod = MODERATION_LABELS[listing.moderation_status]
              const isBusy = busyId === listing.id
              const isArchived = listing.availability_status === 'archived'

              return (
                <article key={listing.id} className="rounded-lg border border-line bg-paper p-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className="text-xs font-medium text-muted">
                        {listing.product_category} · {listing.product_name} · Seller:{' '}
                        {listing.farmer_display_name}
                      </p>
                      <h4 className="mt-0.5 text-base font-semibold text-ink">{listing.title}</h4>
                      <p className="mt-1 text-sm font-medium text-ink">
                        {formatMoneyMinor(listing.price_minor, listing.currency)} / {listing.unit}
                        <span className="ml-3 font-normal text-muted">
                          Stock: {listing.available_quantity} {listing.unit}
                        </span>
                      </p>
                      <p className="mt-1 text-xs text-muted">Location: {listing.location_label}</p>
                    </div>

                    <div className="flex flex-wrap gap-1.5">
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
                  </div>

                  {!isArchived ? (
                    <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-line pt-3">
                      <label htmlFor={`reason-${listing.id}`} className="sr-only">
                        Moderation reason for {listing.title}
                      </label>
                      <input
                        id={`reason-${listing.id}`}
                        type="text"
                        value={reasons[listing.id] ?? ''}
                        onChange={(e) =>
                          setReasons((prev) => ({ ...prev, [listing.id]: e.target.value }))
                        }
                        placeholder="Reason (required for reject or pause)"
                        className="min-w-56 flex-1 rounded-md border border-line bg-card px-3 py-1.5 text-xs"
                      />
                      {listing.moderation_status !== 'approved' ? (
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => void handleModerate(listing, 'approve')}
                          className="rounded-md bg-field px-3 py-1.5 text-xs font-semibold text-white hover:bg-field-dark disabled:opacity-60"
                        >
                          Approve
                        </button>
                      ) : null}
                      {listing.moderation_status !== 'rejected' ? (
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => void handleModerate(listing, 'reject')}
                          className="rounded-md border border-red-200 bg-card px-3 py-1.5 text-xs font-semibold text-red-800 hover:bg-red-50 disabled:opacity-60"
                        >
                          Reject
                        </button>
                      ) : null}
                      {listing.moderation_status !== 'paused_by_admin' ? (
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => void handleModerate(listing, 'pause_by_admin')}
                          className="rounded-md border border-amber-300 bg-card px-3 py-1.5 text-xs font-semibold text-amber-900 hover:bg-amber-50 disabled:opacity-60"
                        >
                          Pause by admin
                        </button>
                      ) : null}
                    </div>
                  ) : null}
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
                  {loadingMore ? 'Loading...' : 'Load more'}
                </button>
              </div>
            ) : null}
          </div>
        )}
      </div>
    </section>
  )
}
