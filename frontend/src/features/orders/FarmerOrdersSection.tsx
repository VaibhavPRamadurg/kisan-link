import { useEffect, useState } from 'react'

import { ApiError } from '../../api/client'
import { useLanguage } from '../i18n/useLanguage'
import { formatMoneyMinor } from '../listings/format'
import { OrderDeliveryStatusBadge } from '../logistics/OrderDeliveryStatus'
import { listOrders, transitionOrderStatus } from './api'
import { formatOrderTimestamp, ORDER_STATUS_BADGES } from './format'
import type { OrderRecord, OrderStatus } from './types'

const NEXT_FULFILLMENT_STEP: Partial<Record<OrderStatus, { target: OrderStatus; label: string }>> =
  {
    confirmed: { target: 'preparing', label: 'Start preparing' },
    preparing: {
      target: 'ready_for_pickup_or_delivery',
      label: 'Mark ready for pickup / delivery',
    },
    ready_for_pickup_or_delivery: { target: 'completed', label: 'Mark completed' },
  }

export function FarmerOrdersSection() {
  const { t } = useLanguage()
  const [orders, setOrders] = useState<OrderRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    void listOrders({ limit: 20 })
      .then((res) => {
        if (!active) return
        setOrders(res.items)
        setError(null)
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof ApiError ? err.message : 'Unable to load incoming orders.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  async function handleAdvance(order: OrderRecord, target: OrderStatus) {
    setBusyId(order.id)
    setError(null)
    setStatusMessage(null)
    try {
      const updated = await transitionOrderStatus(order.id, target)
      setOrders((prev) => prev.map((o) => (o.id === updated.id ? updated : o)))
      setStatusMessage(
        `Order #${updated.id.slice(0, 8)} updated to ${ORDER_STATUS_BADGES[updated.status].label}.`,
      )
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to update order status.')
    } finally {
      setBusyId(null)
    }
  }

  return (
    <section
      aria-labelledby="farmer-orders-heading"
      className="rounded-lg border border-line bg-card p-6"
    >
      <h3 id="farmer-orders-heading" className="text-lg font-semibold text-ink">
        {t('orders.farmerHeading')}
      </h3>
      <p className="mt-1 text-sm text-muted">
        Orders containing your produce listings appear here. Advance fulfillment only after
        simulated payment is confirmed.
      </p>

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
          Loading incoming orders…
        </p>
      ) : orders.length === 0 ? (
        <p className="mt-4 rounded-md border border-dashed border-line bg-paper p-4 text-sm text-muted">
          No consumer orders for your listings yet.
        </p>
      ) : (
        <div className="mt-4 flex flex-col gap-3">
          {orders.map((order) => {
            const badge = ORDER_STATUS_BADGES[order.status]
            const nextStep = NEXT_FULFILLMENT_STEP[order.status]
            return (
              <article key={order.id} className="rounded-md border border-line bg-paper p-4 text-sm">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="font-semibold text-ink">Order #{order.id.slice(0, 8)}</p>
                    <p className="text-xs text-muted">
                      Placed {formatOrderTimestamp(order.created_at)} · Delivery area:{' '}
                      {order.delivery_address_snapshot.city ?? '—'},{' '}
                      {order.delivery_address_snapshot.state ?? '—'}
                    </p>
                  </div>
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${badge.tone}`}
                  >
                    {badge.label}
                  </span>
                </div>

                <ul className="mt-2 flex flex-col gap-1 text-xs text-muted">
                  {order.lines.map((line) => (
                    <li key={line.id}>
                      <span className="font-medium text-ink">{line.listing_title_snapshot}</span> —{' '}
                      {line.quantity} {line.unit_snapshot} (
                      {formatMoneyMinor(line.line_total_minor, line.currency)})
                    </li>
                  ))}
                </ul>

                <OrderDeliveryStatusBadge orderId={order.id} />

                {nextStep ? (
                  <button
                    type="button"
                    disabled={busyId === order.id}
                    onClick={() => handleAdvance(order, nextStep.target)}
                    className="mt-3 rounded-md bg-field px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-60"
                  >
                    {busyId === order.id ? 'Updating…' : nextStep.label}
                  </button>
                ) : null}
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}
