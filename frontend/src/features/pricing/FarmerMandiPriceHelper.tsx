import { useEffect, useState } from 'react'

import { useLanguage } from '../i18n/useLanguage'
import { formatMoneyMinor } from '../listings/format'
import type { ProduceUnit } from '../listings/types'
import { getProductPriceSummary } from './api'
import { formatObservedTimestamp } from './format'
import type { ProductPriceSummary } from './types'

interface FarmerMandiPriceHelperProps {
  productId: string
  unit: ProduceUnit
  onApplyPrice: (majorAmount: string) => void
}

export function FarmerMandiPriceHelper({
  productId,
  unit,
  onApplyPrice,
}: FarmerMandiPriceHelperProps) {
  const { t } = useLanguage()
  const [summary, setSummary] = useState<ProductPriceSummary | null>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!productId) {
      return
    }
    let active = true
    void Promise.resolve()
      .then(() => {
        if (active) setLoading(true)
        return getProductPriceSummary(productId, { display_unit: unit })
      })
      .then((res) => {
        if (active) setSummary(res)
      })
      .catch(() => {
        if (active) setSummary(null)
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [productId, unit])

  if (!productId) {
    return null
  }

  if (loading) {
    return (
      <div className="sm:col-span-2 rounded-md border border-line bg-card px-3 py-2 text-xs text-muted">
        Checking mandi price reference for this crop…
      </div>
    )
  }

  const verified = summary?.latest_verified
  const fallbackObs = summary?.latest_estimate ?? summary?.latest_unverified_or_demo

  if (!verified && !fallbackObs) {
    return (
      <div className="sm:col-span-2 rounded-md border border-dashed border-line bg-card px-3 py-2 text-xs text-muted">
        {t('prices.noMandiRef')}
      </div>
    )
  }

  const obs = verified ?? fallbackObs
  if (!obs) {
    return null
  }

  const effectiveMinor =
    obs.display_unit === unit && obs.display_price_minor !== null
      ? obs.display_price_minor
      : obs.unit === unit
        ? obs.price_minor
        : null

  const effectiveMajor = effectiveMinor !== null ? (effectiveMinor / 100).toFixed(2) : null
  const minQtl =
    obs.input_summary && typeof obs.input_summary.min_price_inr_qtl === 'string'
      ? obs.input_summary.min_price_inr_qtl
      : null
  const maxQtl =
    obs.input_summary && typeof obs.input_summary.max_price_inr_qtl === 'string'
      ? obs.input_summary.max_price_inr_qtl
      : null

  return (
    <div
      className={`sm:col-span-2 rounded-xl border px-3.5 py-2.5 text-xs ${
        verified
          ? 'border-emerald-300 bg-emerald-50/75 text-emerald-950 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-100'
          : 'border-amber-300 bg-amber-50/75 text-amber-950 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-100'
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="font-semibold">
            {verified
              ? `${t('prices.verifiedMandiRef')} · ${obs.market_name} (${obs.district}, ${obs.state})`
              : `Reference Price (${obs.verification_status} — not verified) · ${obs.market_name}`}
          </p>
          <p className="mt-0.5 opacity-95">
            Modal:{' '}
            <span className="font-semibold">
              {effectiveMinor !== null
                ? `${formatMoneyMinor(effectiveMinor, obs.currency)} / ${unit}`
                : `${formatMoneyMinor(obs.price_minor, obs.currency)} / ${obs.unit}`}
            </span>
            {minQtl && maxQtl ? ` · Range: ₹${minQtl}–₹${maxQtl}/qtl` : ''} ·{' '}
            {formatObservedTimestamp(obs.observed_at)}
          </p>
        </div>
        {effectiveMajor ? (
          <button
            type="button"
            onClick={() => onApplyPrice(effectiveMajor)}
            className="cursor-pointer rounded-lg border border-field bg-card px-2.5 py-1 text-xs font-semibold text-field-ink transition hover:bg-field hover:text-white"
          >
            {t('prices.applyPrice', { amount: effectiveMajor, unit })}
          </button>
        ) : null}
      </div>
    </div>
  )
}
