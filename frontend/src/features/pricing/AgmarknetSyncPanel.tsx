import { useEffect, useState } from 'react'

import { ApiError } from '../../api/client'
import { useLanguage } from '../i18n/useLanguage'
import { fetchAgmarknetStatus, syncAgmarknetPrices } from './api'
import type { AgmarknetStatus, AgmarknetSyncSummary } from './types'

export function AgmarknetSyncPanel({ onSynced }: { onSynced?: () => void }) {
  const { t } = useLanguage()
  const [status, setStatus] = useState<AgmarknetStatus | null>(null)
  const [stateFilter, setStateFilter] = useState('')
  const [districtFilter, setDistrictFilter] = useState('')
  const [commodityFilter, setCommodityFilter] = useState('')
  const [limit, setLimit] = useState('150')

  const [syncing, setSyncing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<AgmarknetSyncSummary | null>(null)

  useEffect(() => {
    let active = true
    void fetchAgmarknetStatus()
      .then((res) => {
        if (active) setStatus(res)
      })
      .catch(() => {
        // Leave status null if unavailable
      })
    return () => {
      active = false
    }
  }, [])

  async function handleSync(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setError(null)
    setResult(null)
    setSyncing(true)
    try {
      const parsedLimit = Math.max(1, Math.min(500, Number(limit) || 150))
      const summary = await syncAgmarknetPrices({
        state: stateFilter.trim() || undefined,
        district: districtFilter.trim() || undefined,
        commodity: commodityFilter.trim() || undefined,
        limit: parsedLimit,
      })
      setResult(summary)
      onSynced?.()
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : 'Unable to sync Agmarknet mandi prices right now.',
      )
    } finally {
      setSyncing(false)
    }
  }

  return (
    <form
      aria-labelledby="agmarknet-sync-heading"
      onSubmit={handleSync}
      className="mt-5 rounded-md border border-field/30 bg-field/5 p-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h4 id="agmarknet-sync-heading" className="text-base font-semibold text-ink">
            {t('admin.agmHeading')}
          </h4>
          <p className="mt-0.5 text-xs text-muted">
            Pulls real daily wholesale min/modal/max prices directly from Ministry of Agriculture
            mandi records and stores them as Verified observations with automatic deduplication.
          </p>
        </div>
        {status ? (
          <span
            className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
              status.is_configured
                ? 'border-emerald-300 bg-emerald-50 text-emerald-950'
                : 'border-amber-300 bg-amber-50 text-amber-950'
            }`}
          >
            {status.is_configured ? 'data.gov.in API key configured' : 'DATA_GOV_IN_API_KEY not set'}
          </span>
        ) : null}
      </div>

      <div className="mt-3 grid gap-3 sm:grid-cols-4">
        <div>
          <label htmlFor="agm-state" className="block text-xs font-medium text-ink">
            State (optional)
          </label>
          <input
            id="agm-state"
            type="text"
            placeholder="e.g. Karnataka"
            value={stateFilter}
            onChange={(e) => setStateFilter(e.target.value)}
            className="mt-1 w-full rounded-md border border-line bg-card px-2.5 py-1.5 text-xs"
          />
        </div>
        <div>
          <label htmlFor="agm-district" className="block text-xs font-medium text-ink">
            District (optional)
          </label>
          <input
            id="agm-district"
            type="text"
            placeholder="e.g. Belgaum"
            value={districtFilter}
            onChange={(e) => setDistrictFilter(e.target.value)}
            className="mt-1 w-full rounded-md border border-line bg-card px-2.5 py-1.5 text-xs"
          />
        </div>
        <div>
          <label htmlFor="agm-commodity" className="block text-xs font-medium text-ink">
            Commodity (optional)
          </label>
          <input
            id="agm-commodity"
            type="text"
            placeholder="e.g. Tomato"
            value={commodityFilter}
            onChange={(e) => setCommodityFilter(e.target.value)}
            className="mt-1 w-full rounded-md border border-line bg-card px-2.5 py-1.5 text-xs"
          />
        </div>
        <div>
          <label htmlFor="agm-limit" className="block text-xs font-medium text-ink">
            Max rows (1–500)
          </label>
          <input
            id="agm-limit"
            type="number"
            min={1}
            max={500}
            value={limit}
            onChange={(e) => setLimit(e.target.value)}
            className="mt-1 w-full rounded-md border border-line bg-card px-2.5 py-1.5 text-xs"
          />
        </div>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-3">
        <button
          type="submit"
          disabled={syncing}
          className="rounded-md bg-field px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-field-dark disabled:opacity-60"
        >
          {syncing ? t('admin.agmSyncing') : t('admin.agmSyncBtn')}
        </button>
        {status && !status.is_configured ? (
          <p className="text-xs text-muted">
            Get a free API key at <span className="font-medium text-ink">data.gov.in</span> and add{' '}
            <code>DATA_GOV_IN_API_KEY</code> to <code>.env</code>.
          </p>
        ) : null}
      </div>

      <div aria-live="polite" className="mt-3 text-xs">
        {error ? (
          <p role="alert" className="rounded border border-red-300 bg-red-50 px-3 py-2 text-red-900">
            {error}
          </p>
        ) : null}
        {result ? (
          <div className="rounded border border-emerald-300 bg-emerald-50 px-3 py-2 text-emerald-950">
            <p className="font-semibold">
              Synced from {result.source_name}: {result.inserted_observations} new verified
              observations inserted
            </p>
            <p className="mt-0.5">
              Fetched {result.fetched_records} rows · Matched {result.matched_records} catalog crops
              · Skipped {result.skipped_duplicates} duplicates
            </p>
            {result.unmatched_commodities.length > 0 ? (
              <p className="mt-0.5 text-emerald-900/80">
                Unmatched commodities skipped: {result.unmatched_commodities.slice(0, 6).join(', ')}
              </p>
            ) : null}
          </div>
        ) : null}
      </div>
    </form>
  )
}
