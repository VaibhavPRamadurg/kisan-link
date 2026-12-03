import { useEffect, useState } from 'react'

import { fetchOrderDeliveryStatus } from './api'
import { DELIVERY_STATUS_BADGES, formatDeliveryWindow } from './format'
import type { OrderDeliveryStatus } from './types'

export function OrderDeliveryStatusBadge({ orderId }: { orderId: string }) {
  const [delivery, setDelivery] = useState<OrderDeliveryStatus | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    void fetchOrderDeliveryStatus(orderId)
      .then((res) => {
        if (active) setDelivery(res)
      })
      .catch(() => {
        // Leave hidden if unable to fetch
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [orderId])

  if (loading || !delivery) {
    return null
  }

  const badge = DELIVERY_STATUS_BADGES[delivery.status]
  return (
    <div className="mt-2 rounded-md border border-line bg-card px-3 py-2 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className={`rounded-full border px-2 py-0.5 font-semibold ${badge.tone}`}>
          {badge.label}
        </span>
        {delivery.batch_code ? (
          <span className="font-medium text-ink">
            Batch {delivery.batch_code}
            {delivery.route_label ? ` · ${delivery.route_label}` : ''}
          </span>
        ) : null}
      </div>
      <p className="mt-1 text-muted">{delivery.status_summary}</p>
      {delivery.window_start_at && delivery.window_end_at ? (
        <p className="mt-0.5 text-ink">
          Window: {formatDeliveryWindow(delivery.window_start_at, delivery.window_end_at)}
        </p>
      ) : null}
    </div>
  )
}
