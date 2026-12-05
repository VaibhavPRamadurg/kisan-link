import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { ApiError } from '../../api/client'
import { useAuth } from '../auth/useAuth'
import { useLanguage } from '../i18n/useLanguage'
import { upsertCartItem } from '../orders/api'
import { ListingPriceContext } from '../pricing/ListingPriceContext'
import { getPublicListing } from './api'
import { formatMoneyMinor } from './format'
import type { PublicListing } from './types'

export function ListingDetailPage() {
  const { user } = useAuth()
  const { t } = useLanguage()
  const { listingId } = useParams<{ listingId: string }>()
  const [listing, setListing] = useState<PublicListing | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [notFound, setNotFound] = useState(false)
  const [quantity, setQuantity] = useState('1')
  const [addingToCart, setAddingToCart] = useState(false)
  const [cartFeedback, setCartFeedback] = useState<string | null>(null)
  const [cartError, setCartError] = useState<string | null>(null)

  useEffect(() => {
    if (!listingId) {
      return
    }
    let active = true
    void getPublicListing(listingId)
      .then((res) => {
        if (!active) return
        setListing(res)
        setNotFound(false)
        setError(null)
      })
      .catch((err: unknown) => {
        if (!active) return
        if (err instanceof ApiError && err.status === 404) {
          setNotFound(true)
        } else {
          setError(err instanceof ApiError ? err.message : 'Unable to load listing details.')
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [listingId])

  if (!listingId || notFound) {
    return (
      <section className="rounded-lg border border-line bg-card p-6">
        <h2 className="text-xl font-semibold text-ink">Listing unavailable</h2>
        <p className="mt-2 text-sm text-muted">
          This produce listing does not exist, has been paused, is out of stock, or is awaiting
          admin review.
        </p>
        <Link
          to="/consumer"
          className="mt-4 inline-block rounded-md border border-line bg-paper px-3.5 py-2 text-sm font-medium text-ink hover:bg-line/40"
        >
          Back to produce catalog
        </Link>
      </section>
    )
  }

  if (loading) {
    return (
      <section className="rounded-lg border border-line bg-card p-6">
        <p className="text-sm text-muted">Loading produce listing...</p>
      </section>
    )
  }

  if (error || !listing) {
    return (
      <section className="rounded-lg border border-line bg-card p-6">
        <p role="alert" className="text-sm text-red-900">
          {error ?? 'Unable to load listing.'}
        </p>
        <Link
          to="/consumer"
          className="mt-4 inline-block rounded-md border border-line bg-paper px-3.5 py-2 text-sm font-medium text-ink hover:bg-line/40"
        >
          Back to produce catalog
        </Link>
      </section>
    )
  }

  return (
    <article className="rounded-2xl border border-line bg-card p-6 shadow-xs">
      <Link to="/consumer" className="text-sm font-medium text-field-ink hover:underline">
        {t('listings.backToCatalog')}
      </Link>

      <div className="mt-4 flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold tracking-wide text-field-ink uppercase">
            {listing.product_category} · {listing.product_name}
          </p>
          <h2 className="mt-1 text-2xl font-bold tracking-tight text-ink sm:text-3xl">{listing.title}</h2>
          <p className="mt-1 text-sm text-muted">
            Seller: <span className="font-medium text-ink">{listing.farmer_display_name}</span> ·
            Area: <span className="font-medium text-ink">{listing.location_label}</span>
          </p>
        </div>

        <div className="rounded-xl border border-line bg-paper px-4 py-3 text-right">
          <p className="text-2xl font-bold text-field-ink">
            {formatMoneyMinor(listing.price_minor, listing.currency)}
          </p>
          <p className="text-xs text-muted">per {listing.unit}</p>
        </div>
      </div>

      <dl className="mt-6 grid gap-3 sm:grid-cols-3">
        <div className="rounded-md bg-paper p-3">
          <dt className="text-xs font-medium text-muted">Available stock</dt>
          <dd className="mt-1 text-sm font-semibold text-ink">
            {listing.available_quantity} {listing.unit}
          </dd>
        </div>
        <div className="rounded-md bg-paper p-3">
          <dt className="text-xs font-medium text-muted">Quality grade</dt>
          <dd className="mt-1 text-sm font-semibold text-ink">
            {listing.quality_grade ?? 'Not specified'}
          </dd>
        </div>
        <div className="rounded-md bg-paper p-3">
          <dt className="text-xs font-medium text-muted">Harvest date</dt>
          <dd className="mt-1 text-sm font-semibold text-ink">
            {listing.harvest_date ?? 'Not specified'}
          </dd>
        </div>
      </dl>

      {listing.description ? (
        <div className="mt-6">
          <h3 className="text-sm font-semibold text-ink">Farmer notes</h3>
          <p className="mt-1 text-sm text-muted whitespace-pre-line">{listing.description}</p>
        </div>
      ) : null}

      <ListingPriceContext
        productId={listing.product_id}
        productName={listing.product_name}
        listingUnit={listing.unit}
      />

      {user?.role === 'consumer' ? (
        <form
          onSubmit={async (e) => {
            e.preventDefault()
            setCartError(null)
            setCartFeedback(null)
            setAddingToCart(true)
            try {
              await upsertCartItem(listing.id, quantity.trim())
              setCartFeedback(
                `Added ${quantity.trim()} ${listing.unit} of "${listing.title}" to your cart.`,
              )
            } catch (err) {
              setCartError(err instanceof ApiError ? err.message : 'Unable to add item to cart.')
            } finally {
              setAddingToCart(false)
            }
          }}
          className="mt-6 flex flex-col gap-3 rounded-md border border-line bg-paper p-4"
        >
          <div className="flex flex-wrap items-end gap-3">
            <div className="flex flex-col gap-1">
              <label htmlFor="add-cart-qty" className="text-xs font-medium text-ink">
                Quantity ({listing.unit})
              </label>
              <input
                id="add-cart-qty"
                name="quantity"
                type="text"
                inputMode="decimal"
                required
                value={quantity}
                onChange={(e) => setQuantity(e.target.value)}
                className="w-28 rounded-md border border-line bg-card px-3 py-2 text-sm"
              />
            </div>
            <button
              type="submit"
              disabled={addingToCart}
              className="rounded-md bg-field px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
            >
              {addingToCart ? t('listings.adding') : t('listings.addToCart')}
            </button>
            <Link
              to="/consumer?tab=orders"
              className="rounded-md border border-line bg-card px-3.5 py-2 text-sm font-medium text-ink"
            >
              {t('listings.goToCart')}
            </Link>
          </div>
          <p className="text-xs text-muted">
            Checkout uses clearly labelled simulated payments (no real charge). Private farmer
            contact details and exact farm coordinates are never shown publicly.
          </p>
          <div aria-live="polite" className="text-xs">
            {cartError ? <p className="text-red-700 dark:text-red-300">{cartError}</p> : null}
            {cartFeedback ? (
              <p className="font-medium text-emerald-800 dark:text-emerald-300">{cartFeedback}</p>
            ) : null}
          </div>
        </form>
      ) : (
        <div
          role="note"
          className="mt-6 rounded-md border border-line bg-paper p-4 text-sm text-muted"
        >
          <p className="font-medium text-ink">Consumer ordering</p>
          <p className="mt-1">
            Sign in with a consumer account to add produce to your cart and place an order with
            simulated payment. Private farmer contact details and exact farm coordinates are never
            shown publicly.
          </p>
        </div>
      )}
    </article>
  )
}
