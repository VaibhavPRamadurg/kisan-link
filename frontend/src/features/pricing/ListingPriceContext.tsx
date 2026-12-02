import { useEffect, useState } from 'react'

import { ApiError } from '../../api/client'
import type { ProduceUnit } from '../listings/types'
import { getProductPriceSummary } from './api'
import { FRESHNESS_BADGES } from './format'
import { PriceObservationCard } from './PriceObservationCard'
import type { ProductPriceSummary } from './types'

export function ListingPriceContext({
  productId,
  productName,
  listingUnit,
}: {
  productId: string
  productName: string
  listingUnit: ProduceUnit
}) {
  const [summary, setSummary] = useState<ProductPriceSummary | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    void getProductPriceSummary(productId, { display_unit: listingUnit })
      .then((res) => {
        if (!active) return
        setSummary(res)
        setError(null)
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof ApiError ? err.message : 'Unable to load market price context.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [productId, listingUnit])

  return (
    <section
      aria-labelledby="listing-price-context-heading"
      className="mt-6 rounded-md border border-line bg-paper/40 p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 id="listing-price-context-heading" className="text-sm font-semibold text-ink">
          Market price context for {productName}
        </h3>
        {summary ? (
          <span
            className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
              FRESHNESS_BADGES[summary.overall_status].tone
            }`}
          >
            {FRESHNESS_BADGES[summary.overall_status].label}
          </span>
        ) : null}
      </div>

      {loading ? (
        <p className="mt-2 text-xs text-muted" role="status">
          Checking market price observations…
        </p>
      ) : null}

      {error ? (
        <p role="alert" className="mt-2 text-xs text-red-900">
          {error}
        </p>
      ) : null}

      {!loading && summary ? (
        <div className="mt-2 flex flex-col gap-3">
          <p className="text-xs text-muted">{summary.availability_note}</p>
          {summary.latest_verified ? (
            <PriceObservationCard
              observation={summary.latest_verified}
              headingPrefix="Latest verified market quote"
            />
          ) : null}
          {summary.latest_estimate ? (
            <PriceObservationCard
              observation={summary.latest_estimate}
              headingPrefix="Latest estimate (not verified)"
            />
          ) : null}
          {!summary.latest_verified && summary.latest_unverified_or_demo ? (
            <PriceObservationCard
              observation={summary.latest_unverified_or_demo}
              headingPrefix="Demo / unverified reference"
            />
          ) : null}
        </div>
      ) : null}
    </section>
  )
}
