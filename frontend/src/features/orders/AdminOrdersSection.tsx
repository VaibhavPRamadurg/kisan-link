import { useEffect, useState } from 'react'

import { ApiError } from '../../api/client'
import { useLanguage } from '../i18n/useLanguage'
import { formatMoneyMinor } from '../listings/format'
import { cancelOrder, listOrders } from './api'
import {
  formatOrderTimestamp,
  ORDER_STATUS_BADGES,
  SIMULATED_PAYMENT_BADGES,
} from './format'
import type { OrderRecord, OrderStatus } from './types'

const ALL_STATUSES: OrderStatus[] = [
  'pending_simulated_payment',
  'confirmed',
  'preparing',
  'ready_for_pickup_or_delivery',
  'completed',
  'cancelled',
]

export function AdminOrdersSection() {
  const { t } = useLanguage()
  const [statusFilter, setStatusFilter] = useState<'' | OrderStatus>('')
  const [orders, setOrders] = useState<OrderRecord[]>([])
  const [nextCursor, setNextCursor] = useState<string | null>(null)
  const [reasons, setReasons] = useState<Record<string, string>>({})
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    void listOrders({ limit: 20, status: statusFilter || undefined })
      .then((res) => {
        if (!active) return
        setOrders(res.items)
        setNextCursor(res.next_cursor)
        setError(null)
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof ApiError ? err.message : 'Unable to load orders.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [statusFilter])

  async function handleAdminCancel(order: OrderRecord) {
    const reason = (reasons[order.id] ?? '').trim()
    if (reason.length < 3) {
      setError('Enter a cancellation reason (at least 3 characters) for audit logging.')
      return
    }
    setBusyId(order.id)
    setError(null)
    setStatusMessage(null)
    try {
      const updated = await cancelOrder(order.id, reason)
      setOrders((prev) => prev.map((o) => (o.id === updated.id ? updated : o)))
      setStatusMessage(`Order #${updated.id.slice(0, 8)} cancelled and restocked (audited).`)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to cancel order.')
    } finally {
      setBusyId(null)
    }
  }

  async function handleLoadMore() {
    if (!nextCursor) return
    const res = await listOrders({
      limit: 20,
      status: statusFilter || undefined,
      cursor: nextCursor,
    })
    setOrders((prev) => [...prev, ...res.items])
    setNextCursor(res.next_cursor)
  }

  return (
    <section
      aria-labelledby="admin-orders-heading"
      className="rounded-lg border border-line bg-card p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 id="admin-orders-heading" className="text-lg font-semibold text-ink">
            {t('orders.adminHeading')}
          </h3>
          <p className="mt-1 text-sm text-muted">
            Monitor consumer orders, simulated payment status, and perform audited cancellations.
          </p>
        </div>

        <div>
          <label htmlFor="admin-order-filter" className="sr-only">
            Filter orders by status
          </label>
          <select
            id="admin-order-filter"
            value={statusFilter}
            onChange={(e) => {
              setLoading(true)
              setStatusFilter(e.target.value as '' | OrderStatus)
            }}
            className="rounded-md border border-line bg-paper px-3 py-2 text-sm"
          >
            <option value="">All order statuses</option>
            {ALL_STATUSES.map((st) => (
              <option key={st} value={st}>
                {ORDER_STATUS_BADGES[st].label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div aria-live="polite" className="mt-3 text-sm">
        {error ? (
          <p className="rounded-md border border-red-300 bg-red-50 px-3 py-2 text-red-900">
            {error}
          </p>
        ) : null}
        {statusMessage ? (
          <p className="rounded-md border border-emerald-300 bg-emerald-50 px-3 py-2 text-emerald-900">
            {statusMessage}
          </p>
        ) : null}
      </div>

      {loading ? (
        <p className="mt-4 text-sm text-muted" role="status">
          Loading orders…
        </p>
      ) : orders.length === 0 ? (
        <p className="mt-4 rounded-md border border-dashed border-line bg-paper p-4 text-sm text-muted">
          No orders match this status filter.
        </p>
      ) : (
        <div className="mt-4 flex flex-col gap-3">
          {orders.map((order) => {
            const badge = ORDER_STATUS_BADGES[order.status]
            const pay = order.simulated_payment
            const isTerminal = order.status === 'completed' || order.status === 'cancelled'
            return (
              <article key={order.id} className="rounded-md border border-line bg-paper p-4 text-sm">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="font-semibold text-ink">
                      Order #{order.id.slice(0, 8)} ·{' '}
                      {formatMoneyMinor(order.total_minor, order.currency)}
                    </p>
                    <p className="text-xs text-muted">
                      Placed {formatOrderTimestamp(order.created_at)} · Lines: {order.lines.length}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    <span
                      className={`rounded-full border px-2 py-0.5 text-xs font-semibold ${badge.tone}`}
                    >
                      {badge.label}
                    </span>
                    {pay ? (
                      <span
                        className={`rounded-full border px-2 py-0.5 text-xs font-semibold ${
                          SIMULATED_PAYMENT_BADGES[pay.status].tone
                        }`}
                      >
                        {SIMULATED_PAYMENT_BADGES[pay.status].label}
                      </span>
                    ) : null}
                  </div>
                </div>

                {!isTerminal ? (
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    <label htmlFor={`admin-cancel-${order.id}`} className="sr-only">
                      Admin cancellation reason
                    </label>
                    <input
                      id={`admin-cancel-${order.id}`}
                      type="text"
                      value={reasons[order.id] ?? ''}
                      onChange={(e) =>
                        setReasons((prev) => ({ ...prev, [order.id]: e.target.value }))
                      }
                      placeholder="Mandatory audit reason to cancel"
                      className="flex-1 rounded-md border border-line bg-card px-2.5 py-1 text-xs"
                    />
                    <button
                      type="button"
                      disabled={busyId === order.id}
                      onClick={() => handleAdminCancel(order)}
                      className="rounded-md border border-red-300 bg-red-50 px-3 py-1 text-xs font-semibold text-red-900 disabled:opacity-60"
                    >
                      Cancel & restock
                    </button>
                  </div>
                ) : null}
              </article>
            )
          })}

          {nextCursor ? (
            <button
              type="button"
              onClick={handleLoadMore}
              className="self-start rounded-md border border-line bg-paper px-4 py-2 text-xs font-medium text-ink"
            >
              Load more orders
            </button>
          ) : null}
        </div>
      )}
    </section>
  )
}
