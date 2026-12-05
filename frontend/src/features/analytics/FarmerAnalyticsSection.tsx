import { useEffect, useState } from 'react'

import { ApiError } from '../../api/client'
import { useLanguage } from '../i18n/useLanguage'
import { formatMoneyMinor } from '../listings/format'
import { fetchFarmerAnalyticsSummary } from './api'
import type { FarmerAnalyticsSummary } from './types'

export function FarmerAnalyticsSection() {
  const { t } = useLanguage()
  const [summary, setSummary] = useState<FarmerAnalyticsSummary | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    void fetchFarmerAnalyticsSummary()
      .then((res) => {
        if (!active) return
        setSummary(res)
        setError(null)
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof ApiError ? err.message : 'Unable to load farm summary metrics.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  return (
    <section
      aria-labelledby="farmer-analytics-heading"
      className="rounded-lg border border-line bg-card p-6"
    >
      <h3 id="farmer-analytics-heading" className="text-lg font-semibold text-ink">
        {t('analytics.farmerHeading')}
      </h3>

      {error ? (
        <p role="alert" className="mt-2 text-xs text-red-900">
          {error}
        </p>
      ) : null}

      {loading || !summary ? (
        <p className="mt-2 text-sm text-muted" role="status">
          Loading aggregate metrics…
        </p>
      ) : (
        <>
          <p className="mt-1 text-xs text-muted">{summary.privacy_note}</p>
          <dl className="mt-4 grid gap-3 sm:grid-cols-4">
            <div className="rounded-md border border-line bg-paper p-3">
              <dt className="text-xs text-muted">Listings (approved / total)</dt>
              <dd className="mt-1 text-lg font-bold text-ink">
                {summary.approved_listings} / {summary.total_listings}
              </dd>
            </div>
            <div className="rounded-md border border-line bg-paper p-3">
              <dt className="text-xs text-muted">Pending review</dt>
              <dd className="mt-1 text-lg font-bold text-ink">
                {summary.pending_review_listings}
              </dd>
            </div>
            <div className="rounded-md border border-line bg-paper p-3">
              <dt className="text-xs text-muted">Confirmed order lines</dt>
              <dd className="mt-1 text-lg font-bold text-ink">
                {summary.confirmed_or_completed_lines_count}
              </dd>
            </div>
            <div className="rounded-xl border border-line bg-paper p-3.5">
              <dt className="text-xs text-muted">Simulated sales total</dt>
              <dd className="mt-1 text-lg font-bold text-field-ink">
                {formatMoneyMinor(summary.simulated_sales_minor, summary.currency)}
              </dd>
            </div>
          </dl>
        </>
      )}
    </section>
  )
}
