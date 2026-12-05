import { useEffect, useState } from 'react'

import { ApiError } from '../../api/client'
import { useLanguage } from '../i18n/useLanguage'
import { listProducts } from '../listings/api'
import { formatMoneyMinor, parseMajorToMinor, PRODUCE_UNITS } from '../listings/format'
import type { ProduceUnit, Product } from '../listings/types'
import { AgmarknetSyncPanel } from './AgmarknetSyncPanel'
import {
  createAdminPriceObservation,
  createAdminPriceSource,
  listAdminPriceSources,
} from './api'
import {
  formatObservedTimestamp,
  FRESHNESS_BADGES,
  SOURCE_KIND_LABELS,
  VERIFICATION_BADGES,
} from './format'
import type {
  PriceObservation,
  PriceSource,
  PriceSourceKind,
  PriceVerificationStatus,
} from './types'

const UNIT_LABEL_MAP: Record<ProduceUnit, string> = Object.fromEntries(
  PRODUCE_UNITS.map((item) => [item.value, item.label]),
) as Record<ProduceUnit, string>
const SOURCE_KINDS: PriceSourceKind[] = ['manual', 'verified_observed', 'estimated', 'demo']
const VERIFICATION_STATUSES: PriceVerificationStatus[] = [
  'verified',
  'unverified',
  'estimated',
  'demo',
]

function toLocalDateTimeInputValue(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}`
}

export function AdminPricingSection() {
  const { t } = useLanguage()
  const [products, setProducts] = useState<Product[]>([])
  const [sources, setSources] = useState<PriceSource[]>([])
  const [recentObservations, setRecentObservations] = useState<PriceObservation[]>([])
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)

  // Price source form state
  const [sourceSlug, setSourceSlug] = useState('')
  const [sourceName, setSourceName] = useState('')
  const [sourceKind, setSourceKind] = useState<PriceSourceKind>('manual')
  const [sourceStaleHours, setSourceStaleHours] = useState('48')
  const [sourceDescription, setSourceDescription] = useState('')
  const [sourceUrl, setSourceUrl] = useState('')
  const [submittingSource, setSubmittingSource] = useState(false)
  const [sourceError, setSourceError] = useState<string | null>(null)
  const [sourceSuccess, setSourceSuccess] = useState<string | null>(null)

  // Price observation form state
  const [productId, setProductId] = useState('')
  const [sourceId, setSourceId] = useState('')
  const [verificationStatus, setVerificationStatus] =
    useState<PriceVerificationStatus>('verified')
  const [priceRupees, setPriceRupees] = useState('')
  const [unit, setUnit] = useState<ProduceUnit>('kg')
  const [marketName, setMarketName] = useState('')
  const [district, setDistrict] = useState('')
  const [stateName, setStateName] = useState('')
  const [observedAtLocal, setObservedAtLocal] = useState(() =>
    toLocalDateTimeInputValue(new Date()),
  )
  const [estimateMethod, setEstimateMethod] = useState('')
  const [estimateVersion, setEstimateVersion] = useState('')
  const [confidenceScore, setConfidenceScore] = useState('')
  const [estimateSampleCount, setEstimateSampleCount] = useState('')
  const [notes, setNotes] = useState('')
  const [submittingObs, setSubmittingObs] = useState(false)
  const [obsError, setObsError] = useState<string | null>(null)
  const [obsSuccess, setObsSuccess] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    void Promise.all([listProducts(), listAdminPriceSources()])
      .then(([prodRes, srcRes]) => {
        if (!active) return
        setProducts(prodRes.items)
        setSources(srcRes.items)
        if (prodRes.items.length > 0) {
          setProductId((prev) => prev || prodRes.items[0].id)
          setUnit(prodRes.items[0].default_unit)
        }
        if (srcRes.items.length > 0) {
          setSourceId((prev) => prev || srcRes.items[0].id)
        }
        setLoadError(null)
      })
      .catch((err: unknown) => {
        if (!active) return
        setLoadError(
          err instanceof ApiError ? err.message : 'Unable to load pricing ingestion metadata.',
        )
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  async function handleCreateSource(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setSourceError(null)
    setSourceSuccess(null)

    const staleHours = Number.parseInt(sourceStaleHours, 10)
    if (!Number.isFinite(staleHours) || staleHours <= 0 || staleHours > 720) {
      setSourceError('Freshness window must be between 1 and 720 hours.')
      return
    }

    setSubmittingSource(true)
    try {
      const created = await createAdminPriceSource({
        slug: sourceSlug.trim().toLowerCase(),
        name: sourceName.trim(),
        source_kind: sourceKind,
        default_stale_after_hours: staleHours,
        description: sourceDescription.trim() || undefined,
        attribution_url: sourceUrl.trim() || undefined,
      })
      setSources((prev) => [...prev, created].sort((a, b) => a.name.localeCompare(b.name)))
      setSourceId(created.id)
      setSourceSlug('')
      setSourceName('')
      setSourceDescription('')
      setSourceUrl('')
      setSourceSuccess(`Registered price source "${created.name}" (${created.slug}).`)
    } catch (err) {
      setSourceError(err instanceof ApiError ? err.message : 'Unable to create price source.')
    } finally {
      setSubmittingSource(false)
    }
  }

  async function handleCreateObservation(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setObsError(null)
    setObsSuccess(null)

    const priceMinor = parseMajorToMinor(priceRupees)
    if (priceMinor === null) {
      setObsError('Enter a valid positive price in INR with up to 2 decimals (for example 42.50).')
      return
    }

    const observedDate = new Date(observedAtLocal)
    if (Number.isNaN(observedDate.getTime())) {
      setObsError('Enter a valid observation date and time.')
      return
    }

    let inputSummary: Record<string, unknown> | undefined
    if (verificationStatus === 'estimated') {
      const sampleCount = Number.parseInt(estimateSampleCount, 10)
      if (!estimateMethod.trim() || !estimateVersion.trim() || !confidenceScore.trim()) {
        setObsError(
          'Estimated observations require method, version, confidence score (0–1), and sample count.',
        )
        return
      }
      if (!Number.isFinite(sampleCount) || sampleCount <= 0) {
        setObsError('Enter a positive sample count for the estimate input summary.')
        return
      }
      inputSummary = { sample_count: sampleCount }
    }

    setSubmittingObs(true)
    try {
      const created = await createAdminPriceObservation({
        product_id: productId,
        source_id: sourceId,
        verification_status: verificationStatus,
        price_minor: priceMinor,
        currency: 'INR',
        unit,
        market_name: marketName.trim(),
        district: district.trim(),
        state: stateName.trim(),
        observed_at: observedDate.toISOString(),
        estimate_method:
          verificationStatus === 'estimated' ? estimateMethod.trim() : undefined,
        estimate_version:
          verificationStatus === 'estimated' ? estimateVersion.trim() : undefined,
        confidence_score:
          verificationStatus === 'estimated' ? confidenceScore.trim() : undefined,
        input_summary: inputSummary,
        notes: notes.trim() || undefined,
      })
      setRecentObservations((prev) => [created, ...prev])
      setPriceRupees('')
      setNotes('')
      setObsSuccess(
        `Recorded ${VERIFICATION_BADGES[created.verification_status].label} for ${created.product_name} at ${created.market_name}.`,
      )
    } catch (err) {
      setObsError(err instanceof ApiError ? err.message : 'Unable to record price observation.')
    } finally {
      setSubmittingObs(false)
    }
  }

  return (
    <section
      aria-labelledby="admin-pricing-heading"
      className="rounded-lg border border-line bg-card p-6"
    >
      <div>
        <h3 id="admin-pricing-heading" className="text-lg font-semibold">
          {t('admin.pricingHeading')}
        </h3>
        <p className="mt-1 text-sm text-muted">
          Register price sources and append market observations with explicit provenance. Estimates
          never overwrite verified observations, and demo sources can never record verified prices.
        </p>
      </div>

      {loading ? (
        <p className="mt-4 text-sm text-muted" role="status">
          Loading products and registered price sources…
        </p>
      ) : null}

      {loadError ? (
        <p
          role="alert"
          className="mt-4 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-900"
        >
          {loadError}
        </p>
      ) : null}

      {!loading ? (
        <>
          <AgmarknetSyncPanel
            onSynced={() => {
              void listAdminPriceSources(false)
                .then((res) => setSources(res.items))
                .catch(() => {})
            }}
          />
          <div className="mt-6 grid gap-6 lg:grid-cols-2">
          <form
            aria-labelledby="create-price-source-heading"
            onSubmit={handleCreateSource}
            className="flex flex-col gap-4 rounded-md border border-line bg-paper p-4"
          >
            <h4 id="create-price-source-heading" className="text-base font-semibold">
              1. Register price source
            </h4>

            <fieldset className="flex flex-col gap-3">
              <legend className="sr-only">Price source metadata</legend>

              <div className="flex flex-col gap-1">
                <label htmlFor="price-source-slug" className="text-sm font-medium">
                  Source slug <span aria-hidden="true">*</span>
                </label>
                <input
                  id="price-source-slug"
                  name="slug"
                  type="text"
                  required
                  minLength={3}
                  maxLength={80}
                  autoCapitalize="none"
                  autoCorrect="off"
                  spellCheck={false}
                  value={sourceSlug}
                  onChange={(e) => {
                    setSourceSlug(e.target.value)
                    if (sourceError) setSourceError(null)
                  }}
                  placeholder="belagavi-apmc-bulletin"
                  className="rounded-md border border-line bg-card px-3 py-2 text-sm"
                />
              </div>

              <div className="flex flex-col gap-1">
                <label htmlFor="price-source-name" className="text-sm font-medium">
                  Source name <span aria-hidden="true">*</span>
                </label>
                <input
                  id="price-source-name"
                  name="name"
                  type="text"
                  required
                  minLength={2}
                  maxLength={160}
                  value={sourceName}
                  onChange={(e) => {
                    setSourceName(e.target.value)
                    if (sourceError) setSourceError(null)
                  }}
                  placeholder="Belagavi APMC Daily Bulletin"
                  className="rounded-md border border-line bg-card px-3 py-2 text-sm"
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div className="flex flex-col gap-1">
                  <label htmlFor="price-source-kind" className="text-sm font-medium">
                    Source kind <span aria-hidden="true">*</span>
                  </label>
                  <select
                    id="price-source-kind"
                    name="source_kind"
                    value={sourceKind}
                    onChange={(e) => setSourceKind(e.target.value as PriceSourceKind)}
                    className="rounded-md border border-line bg-card px-3 py-2 text-sm"
                  >
                    {SOURCE_KINDS.map((kind) => (
                      <option key={kind} value={kind}>
                        {SOURCE_KIND_LABELS[kind]}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="flex flex-col gap-1">
                  <label htmlFor="price-source-stale-hours" className="text-sm font-medium">
                    Stale after (hours) <span aria-hidden="true">*</span>
                  </label>
                  <input
                    id="price-source-stale-hours"
                    name="default_stale_after_hours"
                    type="text"
                    inputMode="numeric"
                    required
                    value={sourceStaleHours}
                    onChange={(e) => setSourceStaleHours(e.target.value)}
                    className="rounded-md border border-line bg-card px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="flex flex-col gap-1">
                <label htmlFor="price-source-description" className="text-sm font-medium">
                  Description (optional)
                </label>
                <textarea
                  id="price-source-description"
                  name="description"
                  rows={2}
                  value={sourceDescription}
                  onChange={(e) => setSourceDescription(e.target.value)}
                  className="rounded-md border border-line bg-card px-3 py-2 text-sm"
                />
              </div>

              <div className="flex flex-col gap-1">
                <label htmlFor="price-source-url" className="text-sm font-medium">
                  Attribution URL (optional)
                </label>
                <input
                  id="price-source-url"
                  name="attribution_url"
                  type="url"
                  autoCapitalize="none"
                  autoCorrect="off"
                  spellCheck={false}
                  value={sourceUrl}
                  onChange={(e) => setSourceUrl(e.target.value)}
                  placeholder="https://example.org/apmc-bulletin"
                  className="rounded-md border border-line bg-card px-3 py-2 text-sm"
                />
              </div>
            </fieldset>

            <div aria-live="polite" className="text-sm">
              {sourceError ? (
                <p className="rounded-md border border-red-300 bg-red-50 px-3 py-2 text-red-900">
                  {sourceError}
                </p>
              ) : null}
              {sourceSuccess ? (
                <p className="rounded-md border border-emerald-300 bg-emerald-50 px-3 py-2 text-emerald-900">
                  {sourceSuccess}
                </p>
              ) : null}
            </div>

            <button
              type="submit"
              disabled={submittingSource}
              className="self-start rounded-md bg-field px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
            >
              {submittingSource ? 'Registering…' : 'Register price source'}
            </button>
          </form>

          <form
            aria-labelledby="create-price-observation-heading"
            onSubmit={handleCreateObservation}
            className="flex flex-col gap-4 rounded-md border border-line bg-paper p-4"
          >
            <h4 id="create-price-observation-heading" className="text-base font-semibold">
              2. Record market price observation
            </h4>

            <fieldset className="flex flex-col gap-3">
              <legend className="sr-only">Observation provenance and price details</legend>

              <div className="grid gap-3 sm:grid-cols-2">
                <div className="flex flex-col gap-1">
                  <label htmlFor="obs-product" className="text-sm font-medium">
                    Produce item <span aria-hidden="true">*</span>
                  </label>
                  <select
                    id="obs-product"
                    name="product_id"
                    required
                    value={productId}
                    onChange={(e) => {
                      const nextId = e.target.value
                      setProductId(nextId)
                      const match = products.find((p) => p.id === nextId)
                      if (match) setUnit(match.default_unit)
                    }}
                    className="rounded-md border border-line bg-card px-3 py-2 text-sm"
                  >
                    {products.length === 0 ? (
                      <option value="">No active products</option>
                    ) : null}
                    {products.map((prod) => (
                      <option key={prod.id} value={prod.id}>
                        {prod.name} ({prod.category})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="flex flex-col gap-1">
                  <label htmlFor="obs-source" className="text-sm font-medium">
                    Price source <span aria-hidden="true">*</span>
                  </label>
                  <select
                    id="obs-source"
                    name="source_id"
                    required
                    value={sourceId}
                    onChange={(e) => setSourceId(e.target.value)}
                    className="rounded-md border border-line bg-card px-3 py-2 text-sm"
                  >
                    {sources.length === 0 ? (
                      <option value="">Register a source first</option>
                    ) : null}
                    {sources.map((src) => (
                      <option key={src.id} value={src.id}>
                        {src.name} [{SOURCE_KIND_LABELS[src.source_kind]}]
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-3">
                <div className="flex flex-col gap-1">
                  <label htmlFor="obs-status" className="text-sm font-medium">
                    Status <span aria-hidden="true">*</span>
                  </label>
                  <select
                    id="obs-status"
                    name="verification_status"
                    value={verificationStatus}
                    onChange={(e) =>
                      setVerificationStatus(e.target.value as PriceVerificationStatus)
                    }
                    className="rounded-md border border-line bg-card px-3 py-2 text-sm"
                  >
                    {VERIFICATION_STATUSES.map((st) => (
                      <option key={st} value={st}>
                        {VERIFICATION_BADGES[st].label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="flex flex-col gap-1">
                  <label htmlFor="obs-price-inr" className="text-sm font-medium">
                    Price (INR) <span aria-hidden="true">*</span>
                  </label>
                  <input
                    id="obs-price-inr"
                    name="price_inr"
                    type="text"
                    inputMode="decimal"
                    required
                    value={priceRupees}
                    onChange={(e) => {
                      setPriceRupees(e.target.value)
                      if (obsError) setObsError(null)
                    }}
                    placeholder="42.50"
                    className="rounded-md border border-line bg-card px-3 py-2 text-sm"
                  />
                </div>

                <div className="flex flex-col gap-1">
                  <label htmlFor="obs-unit" className="text-sm font-medium">
                    Unit <span aria-hidden="true">*</span>
                  </label>
                  <select
                    id="obs-unit"
                    name="unit"
                    value={unit}
                    onChange={(e) => setUnit(e.target.value as ProduceUnit)}
                    className="rounded-md border border-line bg-card px-3 py-2 text-sm"
                  >
                    {PRODUCE_UNITS.map((u) => (
                      <option key={u.value} value={u.value}>
                        {u.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-3">
                <div className="flex flex-col gap-1">
                  <label htmlFor="obs-market" className="text-sm font-medium">
                    Market / mandi <span aria-hidden="true">*</span>
                  </label>
                  <input
                    id="obs-market"
                    name="market_name"
                    type="text"
                    required
                    minLength={2}
                    maxLength={160}
                    value={marketName}
                    onChange={(e) => setMarketName(e.target.value)}
                    placeholder="Belagavi APMC"
                    className="rounded-md border border-line bg-card px-3 py-2 text-sm"
                  />
                </div>

                <div className="flex flex-col gap-1">
                  <label htmlFor="obs-district" className="text-sm font-medium">
                    District <span aria-hidden="true">*</span>
                  </label>
                  <input
                    id="obs-district"
                    name="district"
                    type="text"
                    required
                    minLength={2}
                    maxLength={120}
                    value={district}
                    onChange={(e) => setDistrict(e.target.value)}
                    placeholder="Belagavi"
                    className="rounded-md border border-line bg-card px-3 py-2 text-sm"
                  />
                </div>

                <div className="flex flex-col gap-1">
                  <label htmlFor="obs-state" className="text-sm font-medium">
                    State <span aria-hidden="true">*</span>
                  </label>
                  <input
                    id="obs-state"
                    name="state"
                    type="text"
                    required
                    minLength={2}
                    maxLength={120}
                    value={stateName}
                    onChange={(e) => setStateName(e.target.value)}
                    placeholder="Karnataka"
                    className="rounded-md border border-line bg-card px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="flex flex-col gap-1">
                <label htmlFor="obs-observed-at" className="text-sm font-medium">
                  Observed date & time <span aria-hidden="true">*</span>
                </label>
                <input
                  id="obs-observed-at"
                  name="observed_at"
                  type="datetime-local"
                  required
                  value={observedAtLocal}
                  onChange={(e) => setObservedAtLocal(e.target.value)}
                  className="rounded-md border border-line bg-card px-3 py-2 text-sm"
                />
              </div>

              {verificationStatus === 'estimated' ? (
                <fieldset className="grid gap-3 rounded-md border border-amber-300 bg-amber-50/60 p-3 sm:grid-cols-2">
                  <legend className="px-1 text-xs font-semibold text-amber-950">
                    Required estimate provenance
                  </legend>
                  <div className="flex flex-col gap-1">
                    <label htmlFor="obs-est-method" className="text-xs font-medium">
                      Method <span aria-hidden="true">*</span>
                    </label>
                    <input
                      id="obs-est-method"
                      name="estimate_method"
                      type="text"
                      required
                      value={estimateMethod}
                      onChange={(e) => setEstimateMethod(e.target.value)}
                      placeholder="weighted_7d_median"
                      className="rounded-md border border-line bg-card px-2 py-1.5 text-sm"
                    />
                  </div>
                  <div className="flex flex-col gap-1">
                    <label htmlFor="obs-est-version" className="text-xs font-medium">
                      Version <span aria-hidden="true">*</span>
                    </label>
                    <input
                      id="obs-est-version"
                      name="estimate_version"
                      type="text"
                      required
                      value={estimateVersion}
                      onChange={(e) => setEstimateVersion(e.target.value)}
                      placeholder="2026.1"
                      className="rounded-md border border-line bg-card px-2 py-1.5 text-sm"
                    />
                  </div>
                  <div className="flex flex-col gap-1">
                    <label htmlFor="obs-est-confidence" className="text-xs font-medium">
                      Confidence (0–1) <span aria-hidden="true">*</span>
                    </label>
                    <input
                      id="obs-est-confidence"
                      name="confidence_score"
                      type="text"
                      inputMode="decimal"
                      required
                      value={confidenceScore}
                      onChange={(e) => setConfidenceScore(e.target.value)}
                      placeholder="0.72"
                      className="rounded-md border border-line bg-card px-2 py-1.5 text-sm"
                    />
                  </div>
                  <div className="flex flex-col gap-1">
                    <label htmlFor="obs-est-samples" className="text-xs font-medium">
                      Input sample count <span aria-hidden="true">*</span>
                    </label>
                    <input
                      id="obs-est-samples"
                      name="sample_count"
                      type="text"
                      inputMode="numeric"
                      required
                      value={estimateSampleCount}
                      onChange={(e) => setEstimateSampleCount(e.target.value)}
                      placeholder="5"
                      className="rounded-md border border-line bg-card px-2 py-1.5 text-sm"
                    />
                  </div>
                </fieldset>
              ) : null}

              <div className="flex flex-col gap-1">
                <label htmlFor="obs-notes" className="text-sm font-medium">
                  Notes (optional)
                </label>
                <textarea
                  id="obs-notes"
                  name="notes"
                  rows={2}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  className="rounded-md border border-line bg-card px-3 py-2 text-sm"
                />
              </div>
            </fieldset>

            <div aria-live="polite" className="text-sm">
              {obsError ? (
                <p className="rounded-md border border-red-300 bg-red-50 px-3 py-2 text-red-900">
                  {obsError}
                </p>
              ) : null}
              {obsSuccess ? (
                <p className="rounded-md border border-emerald-300 bg-emerald-50 px-3 py-2 text-emerald-900">
                  {obsSuccess}
                </p>
              ) : null}
            </div>

            <button
              type="submit"
              disabled={submittingObs || products.length === 0 || sources.length === 0}
              className="self-start rounded-md bg-field px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
            >
              {submittingObs ? 'Recording…' : 'Record price observation'}
            </button>
          </form>
        </div>
        </>
      ) : null}

      {recentObservations.length > 0 ? (
        <div className="mt-6">
          <h4 className="text-sm font-semibold">Recorded in this session</h4>
          <ul className="mt-2 flex flex-col gap-2">
            {recentObservations.map((obs) => {
              const verBadge = VERIFICATION_BADGES[obs.verification_status]
              const freshBadge = FRESHNESS_BADGES[obs.freshness_status]
              return (
                <li
                  key={obs.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-line bg-paper px-3 py-2 text-sm"
                >
                  <div>
                    <span className="font-semibold">{obs.product_name}</span>:{' '}
                    {formatMoneyMinor(obs.price_minor, obs.currency)} / {UNIT_LABEL_MAP[obs.unit]}{' '}
                    · {obs.market_name} ({obs.district}, {obs.state})
                    <p className="text-xs text-muted">
                      Source: {obs.source_name} · Observed: {formatObservedTimestamp(obs.observed_at)}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <span
                      className={`rounded-full border px-2 py-0.5 text-xs font-medium ${verBadge.tone}`}
                    >
                      {verBadge.label}
                    </span>
                    <span
                      className={`rounded-full border px-2 py-0.5 text-xs font-medium ${freshBadge.tone}`}
                    >
                      {freshBadge.label}
                    </span>
                  </div>
                </li>
              )
            })}
          </ul>
        </div>
      ) : null}
    </section>
  )
}
