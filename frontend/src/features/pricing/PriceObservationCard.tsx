import { formatMoneyMinor, PRODUCE_UNITS } from '../listings/format'
import type { ProduceUnit } from '../listings/types'
import { formatObservedTimestamp, FRESHNESS_BADGES, VERIFICATION_BADGES } from './format'
import type { PriceObservation } from './types'

const UNIT_LABEL_MAP: Record<ProduceUnit, string> = Object.fromEntries(
  PRODUCE_UNITS.map((item) => [item.value, item.label]),
) as Record<ProduceUnit, string>

export function PriceObservationCard({
  observation,
  headingPrefix,
}: {
  observation: PriceObservation
  headingPrefix?: string
}) {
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
          <h4 className="text-base font-semibold text-ink">{observation.product_name}</h4>
          <p className="mt-0.5 text-sm text-muted">
            {observation.market_name} · {observation.district}, {observation.state}
          </p>
        </div>

        <div className="text-right">
          <p className="text-lg font-bold text-ink">
            {formatMoneyMinor(observation.price_minor, observation.currency)}
            <span className="text-xs font-normal text-muted">
              {' '}
              / {UNIT_LABEL_MAP[observation.unit]} ({observation.currency})
            </span>
          </p>
          {hasNormalized && observation.display_price_minor !== null && observation.display_unit ? (
            <p className="text-xs text-muted">
              Normalized: {formatMoneyMinor(observation.display_price_minor, observation.currency)}{' '}
              / {UNIT_LABEL_MAP[observation.display_unit]}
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
          <dt className="inline font-medium text-ink">Source: </dt>
          <dd className="inline">{observation.source_name}</dd>
        </div>
        <div>
          <dt className="inline font-medium text-ink">Observed: </dt>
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
        <div className="mt-3 rounded-md border border-emerald-200 bg-emerald-50/70 px-3 py-2 text-xs text-emerald-950">
          <p className="font-semibold">
            Agmarknet wholesale range: ₹{observation.input_summary.min_price_inr_qtl} – ₹
            {observation.input_summary.max_price_inr_qtl} / quintal
            {typeof observation.input_summary.variety === 'string'
              ? ` · Variety: ${observation.input_summary.variety}`
              : ''}
            {typeof observation.input_summary.grade === 'string'
              ? ` · Grade: ${observation.input_summary.grade}`
              : ''}
          </p>
        </div>
      ) : null}

      {observation.notes ? <p className="mt-2 text-xs text-muted">{observation.notes}</p> : null}
    </article>
  )
}
