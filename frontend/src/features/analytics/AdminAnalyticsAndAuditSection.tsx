import { useEffect, useState } from 'react'

import { ApiError } from '../../api/client'
import { useLanguage } from '../i18n/useLanguage'
import { formatMoneyMinor } from '../listings/format'
import { fetchAdminAnalyticsSummary, listAdminAuditEvents, listAdminUsers } from './api'
import type { AdminAnalyticsSummary, AdminUserSummary, AuditEventItem } from './types'

function sumMap(counts: Record<string, number>): number {
  return Object.values(counts).reduce((acc, n) => acc + n, 0)
}

function formatTime(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return new Intl.DateTimeFormat('en-IN', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)
}

export function AdminAnalyticsAndAuditSection() {
  const { t } = useLanguage()
  const [summary, setSummary] = useState<AdminAnalyticsSummary | null>(null)
  const [users, setUsers] = useState<AdminUserSummary[]>([])
  const [auditItems, setAuditItems] = useState<AuditEventItem[]>([])
  const [auditCursor, setAuditCursor] = useState<string | null>(null)
  const [actionFilter, setActionFilter] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    void Promise.all([
      fetchAdminAnalyticsSummary(),
      listAdminUsers(),
      listAdminAuditEvents({ action: actionFilter.trim() || undefined, limit: 15 }),
    ])
      .then(([sumRes, userRes, auditRes]) => {
        if (!active) return
        setSummary(sumRes)
        setUsers(userRes.items)
        setAuditItems(auditRes.items)
        setAuditCursor(auditRes.next_cursor)
        setError(null)
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof ApiError ? err.message : 'Unable to load analytics & audit data.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [actionFilter])

  async function handleLoadMoreAudit() {
    if (!auditCursor) return
    const res = await listAdminAuditEvents({
      action: actionFilter.trim() || undefined,
      limit: 15,
      cursor: auditCursor,
    })
    setAuditItems((prev) => [...prev, ...res.items])
    setAuditCursor(res.next_cursor)
  }

  return (
    <section
      aria-labelledby="admin-analytics-heading"
      className="rounded-lg border border-line bg-card p-6"
    >
      <h3 id="admin-analytics-heading" className="text-lg font-semibold text-ink">
        {t('analytics.adminHeading')}
      </h3>

      {error ? (
        <p role="alert" className="mt-2 text-xs text-red-900">
          {error}
        </p>
      ) : null}

      {loading || !summary ? (
        <p className="mt-3 text-sm text-muted" role="status">
          Loading platform metrics and audit events…
        </p>
      ) : (
        <>
          <p className="mt-1 text-xs text-muted">{summary.privacy_note}</p>

          <dl className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-md border border-line bg-paper p-3">
              <dt className="text-xs text-muted">Accounts (F / C / A)</dt>
              <dd className="mt-1 text-base font-bold text-ink">
                {summary.users_by_role.farmer ?? 0} / {summary.users_by_role.consumer ?? 0} /{' '}
                {summary.users_by_role.admin ?? 0}
              </dd>
            </div>
            <div className="rounded-md border border-line bg-paper p-3">
              <dt className="text-xs text-muted">Listings (approved / total)</dt>
              <dd className="mt-1 text-base font-bold text-ink">
                {summary.listings_by_moderation_status.approved ?? 0} /{' '}
                {sumMap(summary.listings_by_moderation_status)}
              </dd>
            </div>
            <div className="rounded-md border border-line bg-paper p-3">
              <dt className="text-xs text-muted">Simulated GMV (confirmed+)</dt>
              <dd className="mt-1 text-base font-bold text-field-dark">
                {formatMoneyMinor(summary.simulated_gmv_minor, summary.currency)}
              </dd>
            </div>
            <div className="rounded-md border border-line bg-paper p-3">
              <dt className="text-xs text-muted">Batches / Price obs / Crop-ID</dt>
              <dd className="mt-1 text-base font-bold text-ink">
                {sumMap(summary.delivery_batches_by_status)} /{' '}
                {sumMap(summary.price_observations_by_status)} / {summary.crop_id_requests_total}
              </dd>
            </div>
          </dl>

          <div className="mt-6 grid gap-6 lg:grid-cols-2">
            <div>
              <h4 className="text-sm font-semibold text-ink">
                Operational user directory ({users.length}, minimal fields)
              </h4>
              <ul className="mt-2 flex flex-col gap-1.5 text-xs">
                {users.slice(0, 10).map((u) => (
                  <li
                    key={u.id}
                    className="flex items-center justify-between rounded border border-line bg-paper px-3 py-2"
                  >
                    <span>
                      <span className="font-semibold text-ink">
                        {u.full_name ?? 'Unnamed account'}
                      </span>{' '}
                      {u.farm_name ? `(${u.farm_name})` : ''}
                    </span>
                    <span className="rounded-full border border-line bg-card px-2 py-0.5 uppercase">
                      {u.role} · {u.is_active ? 'active' : 'inactive'}
                    </span>
                  </li>
                ))}
              </ul>
            </div>

            <div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-sm font-semibold text-ink">Immutable audit events</h4>
                <label htmlFor="audit-action-filter" className="sr-only">
                  Filter audit events by action
                </label>
                <input
                  id="audit-action-filter"
                  type="search"
                  value={actionFilter}
                  onChange={(e) => setActionFilter(e.target.value)}
                  placeholder="Filter action (e.g. listing.moderate)"
                  className="rounded border border-line bg-paper px-2.5 py-1 text-xs"
                />
              </div>

              <ul className="mt-2 flex flex-col gap-1.5 text-xs">
                {auditItems.map((ev) => (
                  <li key={ev.id} className="rounded border border-line bg-paper px-3 py-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-ink">{ev.action}</span>
                      <span className="text-[11px] text-muted">{formatTime(ev.created_at)}</span>
                    </div>
                    <p className="mt-0.5 text-[11px] text-muted">
                      Target: {ev.target_type} ({ev.target_id.slice(0, 8)})
                    </p>
                  </li>
                ))}
              </ul>

              {auditCursor ? (
                <button
                  type="button"
                  onClick={handleLoadMoreAudit}
                  className="mt-2 rounded border border-line bg-paper px-3 py-1 text-xs font-medium text-ink"
                >
                  Load more audit events
                </button>
              ) : null}
            </div>
          </div>
        </>
      )}
    </section>
  )
}
