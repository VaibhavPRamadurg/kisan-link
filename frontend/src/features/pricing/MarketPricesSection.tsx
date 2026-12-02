import { useEffect, useState } from 'react'

import { ApiError } from '../../api/client'
import { listProducts } from '../listings/api'
import type { ProduceUnit, Product } from '../listings/types'
import { getProductPriceSummary, listPublicPrices } from './api'
import { FRESHNESS_BADGES, VERIFICATION_BADGES } from './format'
import { PriceObservationCard } from './PriceObservationCard'
import type {
  PriceObservation,
  PriceVerificationStatus,
  ProductPriceSummary,
} from './types'

const NORMALIZABLE_UNITS: { value: '' | ProduceUnit; label: string }[] = [
  { value: '', label: 'Original reported unit' },
  { value: 'kg', label: 'Normalize weight to kg' },
  { value: 'quintal', label: 'Normalize weight to quintal (100 kg)' },
]

export function MarketPricesSection() {
  const [products, setProducts] = useState<Product[]>([])
  const [selectedProductId, setSelectedProductId] = useState('')
  const [statusFilter, setStatusFilter] = useState<'' | PriceVerificationStatus>('')
  const [displayUnit, setDisplayUnit] = useState<'' | ProduceUnit>('')
  const [summary, setSummary] = useState<ProductPriceSummary | null>(null)
  const [observations, setObservations] = useState<PriceObservation[]>([])
  const [nextCursor, setNextCursor] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    void listProducts()
      .then((res) => {
        if (!active) return
        setProducts(res.items)
      })
      .catch(() => {
        // Product filter dropdown is optional; list still loads.
      })
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    let active = true
    const listReq = listPublicPrices({
      product_id: selectedProductId || undefined,
      verification_status: statusFilter || undefined,
      display_unit: displayUnit || undefined,
      limit: 12,
    })
    const summaryReq = selectedProductId
      ? getProductPriceSummary(selectedProductId, {
          display_unit: displayUnit || undefined,
        })
      : Promise.resolve(null)

    void Promise.all([listReq, summaryReq])
      .then(([listRes, summaryRes]) => {
        if (!active) return
        setObservations(listRes.items)
        setNextCursor(listRes.next_cursor)
        setSummary(summaryRes)
        setError(null)
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof ApiError ? err.message : 'Unable to load market prices.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [selectedProductId, statusFilter, displayUnit])

  async function handleLoadMore() {
    if (!nextCursor) return
    setLoadingMore(true)
    setError(null)
    try {
      const res = await listPublicPrices({
        product_id: selectedProductId || undefined,
        verification_status: statusFilter || undefined,
        display_unit: displayUnit || undefined,
        limit: 12,
        cursor: nextCursor,
      })
      setObservations((prev) => [...prev, ...res.items])
      setNextCursor(res.next_cursor)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to load more price observations.')
    } finally {
      setLoadingMore(false)
    }
  }

  return (
    <section
      aria-labelledby="market-prices-heading"
      className="rounded-lg border border-line bg-card p-6"
    >
      <div>
        <h3 id="market-prices-heading" className="text-lg font-semibold text-ink">
          Market price intelligence (with provenance)
        </h3>
        <p className="mt-1 text-sm text-muted">
          Every price displays its source, market location, observation time, currency, unit, and
          truthfulness status. Verified quotes, estimates, stale observations, and demo samples are
          never mixed.
        </p>
      </div>

      <search className="mt-4">
        <div className="grid gap-3 sm:grid-cols-3">
          <div className="flex flex-col gap-1">
            <label htmlFor="price-filter-product" className="text-xs font-medium text-muted">
              Produce item
            </label>
            <select
              id="price-filter-product"
              name="product_id"
              value={selectedProductId}
              onChange={(e) => {
                setLoading(true)
                setSelectedProductId(e.target.value)
              }}
              className="rounded-md border border-line bg-paper px-3 py-2 text-sm"
            >
              <option value="">All produce items</option>
              {products.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.category})
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-col gap-1">
            <label htmlFor="price-filter-status" className="text-xs font-medium text-muted">
              Verification status
            </label>
            <select
              id="price-filter-status"
              name="verification_status"
              value={statusFilter}
              onChange={(e) => {
                setLoading(true)
                setStatusFilter(e.target.value as '' | PriceVerificationStatus)
              }}
              className="rounded-md border border-line bg-paper px-3 py-2 text-sm"
            >
              <option value="">All statuses</option>
              {(Object.keys(VERIFICATION_BADGES) as PriceVerificationStatus[]).map((st) => (
                <option key={st} value={st}>
                  {VERIFICATION_BADGES[st].label}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-col gap-1">
            <label htmlFor="price-filter-unit" className="text-xs font-medium text-muted">
              Unit comparison
            </label>
            <select
              id="price-filter-unit"
              name="display_unit"
              value={displayUnit}
              onChange={(e) => {
                setLoading(true)
                setDisplayUnit(e.target.value as '' | ProduceUnit)
              }}
              className="rounded-md border border-line bg-paper px-3 py-2 text-sm"
            >
              {NORMALIZABLE_UNITS.map((opt) => (
                <option key={opt.value || 'orig'} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>
        </div>
      </search>

      {error ? (
        <p
          role="alert"
          className="mt-4 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-900"
        >
          {error}
        </p>
      ) : null}

      {loading ? (
        <p className="mt-4 text-sm text-muted" role="status">
          Loading market price observations…
        </p>
      ) : null}

      {!loading && summary ? (
        <div className="mt-5 rounded-md border border-line bg-paper/50 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h4 className="text-sm font-semibold text-ink">
              Price summary: {summary.product_name}
            </h4>
            <span
              className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                FRESHNESS_BADGES[summary.overall_status].tone
              }`}
            >
              {FRESHNESS_BADGES[summary.overall_status].label}
            </span>
          </div>
          <p className="mt-1 text-xs text-muted">{summary.availability_note}</p>

          {summary.overall_status === 'unavailable' ? (
            <p className="mt-3 rounded-md border border-dashed border-line bg-card p-3 text-sm text-muted">
              Market price unavailable for {summary.product_name}. No observations have been
              recorded yet.
            </p>
          ) : (
            <div className="mt-3 grid gap-3 lg:grid-cols-2">
              {summary.latest_verified ? (
                <PriceObservationCard
                  observation={summary.latest_verified}
                  headingPrefix="Latest verified market quote"
                />
              ) : (
                <div className="rounded-md border border-dashed border-line bg-card p-4 text-sm text-muted">
                  <p className="font-semibold text-ink">No verified market price available</p>
                  <p className="mt-1 text-xs">
                    Estimates and demo samples are shown separately and are never labelled as
                    verified.
                  </p>
                </div>
              )}

              {summary.latest_estimate ? (
                <PriceObservationCard
                  observation={summary.latest_estimate}
                  headingPrefix="Latest estimate (separate from verified)"
                />
              ) : null}

              {summary.latest_unverified_or_demo ? (
                <PriceObservationCard
                  observation={summary.latest_unverified_or_demo}
                  headingPrefix="Latest demo / unverified reference"
                />
              ) : null}
            </div>
          )}
        </div>
      ) : null}

      {!loading ? (
        <div className="mt-5">
          {observations.length === 0 ? (
            <p className="rounded-md border border-dashed border-line bg-paper p-4 text-sm text-muted">
              No market price observations match the selected filters.
            </p>
          ) : (
            <div className="grid gap-3 md:grid-cols-2">
              {observations.map((obs) => (
                <PriceObservationCard key={obs.id} observation={obs} />
              ))}
            </div>
          )}

          {nextCursor ? (
            <button
              type="button"
              onClick={handleLoadMore}
              disabled={loadingMore}
              className="mt-4 rounded-md border border-line bg-paper px-4 py-2 text-sm font-medium text-ink hover:bg-line/40 disabled:opacity-60"
            >
              {loadingMore ? 'Loading more…' : 'Load more market prices'}
            </button>
          ) : null}
        </div>
      ) : null}
    </section>
  )
}
