import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { ApiError } from '../../api/client'
import { listProducts, listPublicListings } from './api'
import { formatMoneyMinor, PRODUCE_UNITS } from './format'
import type { ProduceUnit, Product, PublicListing, PublicListingSort } from './types'

const SORT_OPTIONS: { value: PublicListingSort; label: string }[] = [
  { value: '-created_at', label: 'Newest first' },
  { value: 'created_at', label: 'Oldest first' },
  { value: 'price_minor', label: 'Price: Low to High' },
  { value: '-price_minor', label: 'Price: High to Low' },
]

export function ConsumerCatalogSection() {
  const [products, setProducts] = useState<Product[]>([])
  const [listings, setListings] = useState<PublicListing[]>([])
  const [nextCursor, setNextCursor] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [searchInput, setSearchInput] = useState('')
  const [appliedQuery, setAppliedQuery] = useState('')
  const [category, setCategory] = useState('')
  const [unit, setUnit] = useState<ProduceUnit | ''>('')
  const [sort, setSort] = useState<PublicListingSort>('-created_at')

  useEffect(() => {
    let active = true
    void listProducts()
      .then((res) => {
        if (active) setProducts(res.items)
      })
      .catch(() => {
        // Non-blocking: category dropdown falls back to All categories
      })
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    let active = true
    void listPublicListings({
      limit: 12,
      category: category || undefined,
      unit: unit || undefined,
      q: appliedQuery || undefined,
      sort,
    })
      .then((res) => {
        if (!active) return
        setListings(res.items)
        setNextCursor(res.next_cursor)
        setError(null)
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof ApiError ? err.message : 'Unable to load produce listings.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [category, unit, appliedQuery, sort])

  const categories = Array.from(new Set(products.map((p) => p.category))).sort()

  function handleSearchSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setLoading(true)
    setAppliedQuery(searchInput)
  }

  async function handleLoadMore() {
    if (!nextCursor) return
    setLoadingMore(true)
    setError(null)
    try {
      const res = await listPublicListings({
        limit: 12,
        cursor: nextCursor,
        category: category || undefined,
        unit: unit || undefined,
        q: appliedQuery || undefined,
        sort,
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
      aria-labelledby="consumer-catalog-heading"
      className="rounded-lg border border-line bg-card p-6"
    >
      <div>
        <h3 id="consumer-catalog-heading" className="text-lg font-semibold">
          Browse approved produce
        </h3>
        <p className="mt-1 text-sm text-muted">
          Showing only admin-approved, currently available listings with stock on hand. Ordering and
          simulated checkout arrive in Phase 5.
        </p>
      </div>

      <form
        onSubmit={handleSearchSubmit}
        className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-5"
        aria-label="Filter produce listings"
      >
        <div className="lg:col-span-2">
          <label htmlFor="catalog-search" className="block text-xs font-medium text-muted">
            Search produce
          </label>
          <div className="mt-1 flex gap-2">
            <input
              id="catalog-search"
              type="search"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="e.g. Tomato, Alphonso..."
              className="w-full rounded-md border border-line bg-paper px-3 py-2 text-sm"
            />
            <button
              type="submit"
              className="rounded-md bg-field px-3 py-2 text-sm font-semibold text-white hover:bg-field-dark"
            >
              Search
            </button>
          </div>
        </div>

        <div>
          <label htmlFor="catalog-category" className="block text-xs font-medium text-muted">
            Category
          </label>
          <select
            id="catalog-category"
            value={category}
            onChange={(e) => {
              setLoading(true)
              setCategory(e.target.value)
            }}
            className="mt-1 w-full rounded-md border border-line bg-paper px-3 py-2 text-sm"
          >
            <option value="">All categories</option>
            {categories.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="catalog-unit" className="block text-xs font-medium text-muted">
            Unit
          </label>
          <select
            id="catalog-unit"
            value={unit}
            onChange={(e) => {
              setLoading(true)
              setUnit(e.target.value as ProduceUnit | '')
            }}
            className="mt-1 w-full rounded-md border border-line bg-paper px-3 py-2 text-sm"
          >
            <option value="">All units</option>
            {PRODUCE_UNITS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="catalog-sort" className="block text-xs font-medium text-muted">
            Sort by
          </label>
          <select
            id="catalog-sort"
            value={sort}
            onChange={(e) => {
              setLoading(true)
              setSort(e.target.value as PublicListingSort)
            }}
            className="mt-1 w-full rounded-md border border-line bg-paper px-3 py-2 text-sm"
          >
            {SORT_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
      </form>

      {error ? (
        <p role="alert" className="mt-4 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-900">
          {error}
        </p>
      ) : null}

      <div className="mt-5">
        {loading ? (
          <p className="text-sm text-muted">Loading approved produce listings...</p>
        ) : listings.length === 0 ? (
          <div className="rounded-md border border-dashed border-line bg-paper p-6 text-center">
            <p className="text-sm font-medium text-ink">
              No approved produce listings match your filters right now.
            </p>
            <p className="mt-1 text-xs text-muted">
              Try clearing your filters or check back after farmers and admins publish new stock.
            </p>
          </div>
        ) : (
          <>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {listings.map((listing) => (
                <article
                  key={listing.id}
                  className="flex flex-col justify-between rounded-xl border border-line bg-paper/60 p-4 transition hover:border-field/40 hover:bg-card hover:shadow-sm"
                >
                  <div>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="rounded-full bg-field/10 px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-field-dark">
                        {listing.product_category}
                      </span>
                      {listing.quality_grade ? (
                        <span className="rounded-full border border-line bg-card px-2 py-0.5 text-[11px] font-medium text-muted">
                          Grade {listing.quality_grade}
                        </span>
                      ) : null}
                    </div>
                    <h4 className="mt-2 text-base font-bold text-ink">{listing.title}</h4>
                    <p className="mt-0.5 text-xs text-muted">{listing.product_name}</p>
                    <p className="mt-3 text-xl font-bold text-field-dark">
                      {formatMoneyMinor(listing.price_minor, listing.currency)}{' '}
                      <span className="text-xs font-normal text-muted">/ {listing.unit}</span>
                    </p>
                    <p className="mt-1 text-xs text-muted">
                      Available: <span className="font-medium text-ink">{listing.available_quantity} {listing.unit}</span>
                    </p>
                    <p className="mt-1 text-xs text-muted">
                      Seller: <span className="font-medium text-ink">{listing.farmer_display_name}</span>
                    </p>
                    <p className="mt-0.5 text-xs text-muted">Location: {listing.location_label}</p>
                  </div>

                  <div className="mt-4">
                    <Link
                      to={`/listings/${listing.id}`}
                      className="inline-block w-full rounded-lg bg-field px-3 py-2 text-center text-sm font-semibold text-white transition hover:bg-field-dark"
                    >
                      View details &amp; order
                    </Link>
                  </div>
                </article>
              ))}
            </div>

            {nextCursor ? (
              <div className="mt-5 text-center">
                <button
                  type="button"
                  disabled={loadingMore}
                  onClick={() => void handleLoadMore()}
                  className="rounded-md border border-line bg-card px-4 py-2 text-sm font-medium text-ink hover:bg-line/40 disabled:opacity-60"
                >
                  {loadingMore ? 'Loading...' : 'Load more produce'}
                </button>
              </div>
            ) : null}
          </>
        )}
      </div>
    </section>
  )
}
