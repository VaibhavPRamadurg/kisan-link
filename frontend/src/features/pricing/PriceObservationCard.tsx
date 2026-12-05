import { useLanguage } from '../i18n/useLanguage'
import { formatMoneyMinor } from '../listings/format'
import { formatObservedTimestamp, FRESHNESS_BADGES, VERIFICATION_BADGES } from './format'
import type { PriceObservation } from './types'

export function PriceObservationCard({
  observation,
  headingPrefix,
}: {
  observation: PriceObservation
  headingPrefix?: string
}) {
  const { t, translateProduct, translateUnit } = useLanguage()
  const verBadge = VERIFICATION_BADGES[observation.verification_status]
  const freshBadge = FRESHNESS_BADGES[observation.freshness_status]
  const hasNormalized =
    observation.display_price_minor !== null &&
    observation.display_unit !== null &&
    observation.display_unit !== observation.unit

  return (
    <article className="rounded-md border border-line bg-paper p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          {headingPrefix ? (
            <p className="text-xs font-semibold tracking-wide text-muted uppercase">
              {headingPrefix}
            </p>
          ) : null}
          <h4 className="text-base font-semibold text-ink">
            {translateProduct(observation.product_slug, observation.product_name)}
          </h4>
          <p className="mt-0.5 text-sm text-muted">
            {observation.market_name} · {observation.district}, {observation.state}
          </p>
        </div>

        <div className="text-right">
          <p className="text-lg font-bold text-ink">
            {formatMoneyMinor(observation.price_minor, observation.currency)}
            <span className="text-xs font-normal text-muted">
              {' '}
              / {translateUnit(observation.unit)} ({observation.currency})
            </span>
          </p>
          {hasNormalized && observation.display_price_minor !== null && observation.display_unit ? (
            <p className="text-xs text-muted">
              {t('prices.normalized')}{' '}
              {formatMoneyMinor(observation.display_price_minor, observation.currency)} /{' '}
              {translateUnit(observation.display_unit)}
            </p>
          ) : null}
        </div>
      </div>

      <div className="mt-3 flex flex-wrap gap-2">
        <span className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${verBadge.tone}`}>
          {verBadge.label}
        </span>
        <span
          className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${freshBadge.tone}`}
        >
          {freshBadge.label} ({observation.age_hours}h old · stale after{' '}
          {observation.stale_after_hours}h)
        </span>
      </div>

      <dl className="mt-3 grid gap-2 text-xs text-muted sm:grid-cols-2">
        <div>
          <dt className="inline font-medium text-ink">{t('prices.source')} </dt>
          <dd className="inline">{observation.source_name}</dd>
        </div>
        <div>
          <dt className="inline font-medium text-ink">{t('prices.observed')} </dt>
          <dd className="inline">{formatObservedTimestamp(observation.observed_at)}</dd>
        </div>
      </dl>

      {observation.verification_status === 'estimated' ? (
        <div className="mt-3 rounded-md border border-amber-300 bg-amber-50/70 px-3 py-2 text-xs text-amber-950">
          <p className="font-semibold">Estimate provenance (not a verified market quote)</p>
          <p className="mt-0.5">
            Method: <span className="font-medium">{observation.estimate_method ?? '—'}</span> ·
            Version: <span className="font-medium">{observation.estimate_version ?? '—'}</span> ·
            Confidence:{' '}
            <span className="font-medium">{observation.confidence_score ?? '—'}</span>
          </p>
        </div>
      ) : null}

      {observation.input_summary &&
      typeof observation.input_summary.min_price_inr_qtl === 'string' &&
      typeof observation.input_summary.max_price_inr_qtl === 'string' ? (
        (() => {
          const minVal = Number(observation.input_summary.min_price_inr_qtl)
          const maxVal = Number(observation.input_summary.max_price_inr_qtl)
          const modalVal =
            typeof observation.input_summary.modal_price_inr_qtl === 'string'
              ? Number(observation.input_summary.modal_price_inr_qtl)
              : observation.price_minor / 100
          const span = maxVal > minVal ? maxVal - minVal : 1
          const pct = Math.max(0, Math.min(100, ((modalVal - minVal) / span) * 100))

          return (
            <div className="mt-3 rounded-lg border border-emerald-200 bg-emerald-50/70 px-3 py-2.5 text-xs text-emerald-950">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-semibold">
                  Agmarknet wholesale range (₹/quintal)
                  {typeof observation.input_summary.variety === 'string'
                    ? ` · ${observation.input_summary.variety}`
                    : ''}
                  {typeof observation.input_summary.grade === 'string'
                    ? ` (${observation.input_summary.grade})`
                    : ''}
                </p>
                <span className="font-medium text-emerald-900">
                  Min ₹{observation.input_summary.min_price_inr_qtl} · Modal ₹{modalVal.toFixed(0)}{' '}
                  · Max ₹{observation.input_summary.max_price_inr_qtl}
                </span>
              </div>
              {Number.isFinite(minVal) && Number.isFinite(maxVal) && maxVal > minVal ? (
                <div className="mt-2">
                  <div className="relative h-2 w-full rounded-full bg-emerald-200/80">
                    <div
                      className="absolute top-1/2 h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-field shadow-xs"
                      style={{ left: `${pct}%` }}
                      title={`Modal price: ₹${modalVal.toFixed(0)}/qtl`}
                    />
                  </div>
                </div>
              ) : null}
            </div>
          )
        })()
      ) : null}

      {observation.notes ? <p className="mt-2 text-xs text-muted">{observation.notes}</p> : null}
    </article>
  )
}
