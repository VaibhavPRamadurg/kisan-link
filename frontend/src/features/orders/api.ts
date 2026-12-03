import { requestJson } from '../../api/client'
import type {
  Cart,
  OrderListResponse,
  OrderRecord,
  OrderStatus,
  SimulatedPaymentReceipt,
} from './types'

export function fetchCart(): Promise<Cart> {
  return requestJson<Cart>('/api/v1/cart', { auth: true })
}

export function upsertCartItem(listingId: string, quantity: string): Promise<Cart> {
  return requestJson<Cart>('/api/v1/cart/items', {
    method: 'POST',
    body: { listing_id: listingId, quantity },
    auth: true,
  })
}

export function removeCartItem(listingId: string): Promise<Cart> {
  return requestJson<Cart>(`/api/v1/cart/items/${encodeURIComponent(listingId)}`, {
    method: 'DELETE',
    auth: true,
  })
}

export function clearCart(): Promise<Cart> {
  return requestJson<Cart>('/api/v1/cart', {
    method: 'DELETE',
    auth: true,
  })
}

export function checkoutCart(addressId: string, idempotencyKey: string): Promise<OrderRecord> {
  return requestJson<OrderRecord>('/api/v1/orders/checkout', {
    method: 'POST',
    body: { address_id: addressId, idempotency_key: idempotencyKey },
    auth: true,
  })
}

export function listOrders(params?: {
  status?: OrderStatus
  limit?: number
  cursor?: string
}): Promise<OrderListResponse> {
  const sp = new URLSearchParams()
  if (params?.status) sp.set('status', params.status)
  if (params?.limit) sp.set('limit', String(params.limit))
  if (params?.cursor) sp.set('cursor', params.cursor)
  const qs = sp.toString()
  return requestJson<OrderListResponse>(`/api/v1/orders${qs ? `?${qs}` : ''}`, {
    auth: true,
  })
}

export function transitionOrderStatus(
  orderId: string,
  targetStatus: OrderStatus,
): Promise<OrderRecord> {
  return requestJson<OrderRecord>(`/api/v1/orders/${encodeURIComponent(orderId)}/transition`, {
    method: 'POST',
    body: { target_status: targetStatus },
    auth: true,
  })
}

export function cancelOrder(orderId: string, reason: string): Promise<OrderRecord> {
  return requestJson<OrderRecord>(`/api/v1/orders/${encodeURIComponent(orderId)}/cancel`, {
    method: 'POST',
    body: { reason },
    auth: true,
  })
}

export function confirmSimulatedPayment(
  intentId: string,
  outcome: 'succeed' | 'fail',
  failureReason?: string,
): Promise<SimulatedPaymentReceipt> {
  return requestJson<SimulatedPaymentReceipt>(
    `/api/v1/payments/simulated/${encodeURIComponent(intentId)}/confirm`,
    {
      method: 'POST',
      body: failureReason ? { outcome, failure_reason: failureReason } : { outcome },
      auth: true,
    },
  )
}

export function fetchSimulatedReceipt(intentId: string): Promise<SimulatedPaymentReceipt> {
  return requestJson<SimulatedPaymentReceipt>(
    `/api/v1/payments/simulated/${encodeURIComponent(intentId)}/receipt`,
    { auth: true },
  )
}
