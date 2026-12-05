import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { ApiError } from '../../api/client'
import { useLanguage } from '../i18n/useLanguage'
import { formatMoneyMinor } from '../listings/format'
import { OrderDeliveryStatusBadge } from '../logistics/OrderDeliveryStatus'
import { fetchMyAddresses } from '../users/api'
import type { Address } from '../users/types'
import {
  cancelOrder,
  checkoutCart,
  clearCart,
  confirmSimulatedPayment,
  fetchCart,
  fetchSimulatedReceipt,
  listOrders,
  removeCartItem,
} from './api'
import {
  formatOrderTimestamp,
  ORDER_STATUS_BADGES,
  SIMULATED_PAYMENT_BADGES,
} from './format'
import type { Cart, OrderRecord, SimulatedPaymentReceipt } from './types'

function newIdempotencyKey(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `chk-${crypto.randomUUID()}`
  }
  return `chk-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`
}

export function ConsumerOrdersSection() {
  const { t } = useLanguage()
  const [cart, setCart] = useState<Cart>({ items: [], subtotal_minor: 0, currency: 'INR' })
  const [addresses, setAddresses] = useState<Address[]>([])
  const [selectedAddressId, setSelectedAddressId] = useState('')
  const [checkoutKey, setCheckoutKey] = useState(newIdempotencyKey)

  const [orders, setOrders] = useState<OrderRecord[]>([])
  const [nextCursor, setNextCursor] = useState<string | null>(null)
  const [receiptsByIntent, setReceiptsByIntent] = useState<
    Record<string, SimulatedPaymentReceipt>
  >({})
  const [cancelReasons, setCancelReasons] = useState<Record<string, string>>({})

  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [busyOrderId, setBusyOrderId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    void Promise.all([fetchCart(), fetchMyAddresses(), listOrders({ limit: 10 })])
      .then(([cartRes, addrRes, ordersRes]) => {
        if (!active) return
        setCart(cartRes)
        setAddresses(addrRes)
        const defaultAddr = addrRes.find((a) => a.is_default) ?? addrRes[0]
        if (defaultAddr) {
          setSelectedAddressId(defaultAddr.id)
        }
        setOrders(ordersRes.items)
        setNextCursor(ordersRes.next_cursor)
        setError(null)
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof ApiError ? err.message : 'Unable to load cart and orders.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  async function handleRemoveItem(listingId: string) {
    setBusy(true)
    setError(null)
    try {
      const updated = await removeCartItem(listingId)
      setCart(updated)
      setCheckoutKey(newIdempotencyKey())
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to remove cart item.')
    } finally {
      setBusy(false)
    }
  }

  async function handleClearCart() {
    setBusy(true)
    setError(null)
    try {
      const updated = await clearCart()
      setCart(updated)
      setCheckoutKey(newIdempotencyKey())
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to clear cart.')
    } finally {
      setBusy(false)
    }
  }

  async function handleCheckout(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setError(null)
    setStatusMessage(null)

    if (!selectedAddressId) {
      setError('Select or add a delivery address before placing an order.')
      return
    }
    setBusy(true)
    try {
      const created = await checkoutCart(selectedAddressId, checkoutKey)
      setCart({ items: [], subtotal_minor: 0, currency: 'INR' })
      setOrders((prev) => [created, ...prev.filter((o) => o.id !== created.id)])
      setCheckoutKey(newIdempotencyKey())
      setStatusMessage(
        `Order created (${formatMoneyMinor(created.total_minor, created.currency)}). Complete the simulated payment below to confirm.`,
      )
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Checkout failed.')
    } finally {
      setBusy(false)
    }
  }

  async function handleSimulatePayment(order: OrderRecord, outcome: 'succeed' | 'fail') {
    const intentId = order.simulated_payment?.intent_id
    if (!intentId) return
    setBusyOrderId(order.id)
    setError(null)
    setStatusMessage(null)
    try {
      const receipt = await confirmSimulatedPayment(
        intentId,
        outcome,
        outcome === 'fail' ? 'Simulated consumer test failure' : undefined,
      )
      setReceiptsByIntent((prev) => ({ ...prev, [intentId]: receipt }))
      setOrders((prev) =>
        prev.map((o) =>
          o.id === order.id
            ? {
                ...o,
                status: receipt.order_status,
                simulated_payment: o.simulated_payment
                  ? {
                      ...o.simulated_payment,
                      status: receipt.status,
                      receipt_code: receipt.receipt_code,
                    }
                  : null,
              }
            : o,
        ),
      )
      setStatusMessage(
        outcome === 'succeed'
          ? `Simulated payment succeeded (Receipt ${receipt.receipt_code ?? 'issued'}). No real money was charged.`
          : 'Simulated payment marked as failed. You can retry or cancel this order.',
      )
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to process simulated payment.')
    } finally {
      setBusyOrderId(null)
    }
  }

  async function handleInspectReceipt(intentId: string) {
    setError(null)
    try {
      const receipt = await fetchSimulatedReceipt(intentId)
      setReceiptsByIntent((prev) => ({ ...prev, [intentId]: receipt }))
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to load simulated receipt.')
    }
  }

  async function handleCancelOrder(order: OrderRecord) {
    const reason = (cancelReasons[order.id] ?? '').trim() || 'Cancelled by consumer'
    setBusyOrderId(order.id)
    setError(null)
    setStatusMessage(null)
    try {
      const updated = await cancelOrder(order.id, reason)
      setOrders((prev) => prev.map((o) => (o.id === updated.id ? updated : o)))
      setStatusMessage('Order cancelled and reserved/purchased stock restored.')
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to cancel order.')
    } finally {
      setBusyOrderId(null)
    }
  }

  async function handleLoadMore() {
    if (!nextCursor) return
    setBusy(true)
    try {
      const res = await listOrders({ limit: 10, cursor: nextCursor })
      setOrders((prev) => [...prev, ...res.items])
      setNextCursor(res.next_cursor)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to load more orders.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <section
      aria-labelledby="consumer-orders-heading"
      className="rounded-lg border border-line bg-card p-6"
    >
      <div>
        <h3 id="consumer-orders-heading" className="text-lg font-semibold text-ink">
          {t('orders.consumerHeading')}
        </h3>
        <div
          role="note"
          className="mt-3 rounded-xl border border-amber-300 bg-amber-50/85 p-3.5 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-100"
        >
          <p className="font-semibold">{t('orders.simulatedBanner')}</p>
          <p className="mt-0.5 opacity-90">
            Checkout is in test mode — no real money is charged. Never enter card, UPI, or bank
            details.
          </p>
        </div>
      </div>

      <div aria-live="polite" className="mt-3 text-sm">
        {error ? (
          <p className="rounded-xl border border-red-300 bg-red-50 px-3 py-2 text-red-900 dark:border-red-800 dark:bg-red-950/60 dark:text-red-200">
            {error}
          </p>
        ) : null}
        {statusMessage ? (
          <p className="rounded-xl border border-emerald-300 bg-emerald-50 px-3 py-2 text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200">
            {statusMessage}
          </p>
        ) : null}
      </div>

      {loading ? (
        <p className="mt-4 text-sm text-muted" role="status">
          Loading cart and order history…
        </p>
      ) : (
        <div className="mt-5 grid gap-6 lg:grid-cols-2">
          <form
            aria-labelledby="cart-checkout-heading"
            onSubmit={handleCheckout}
            className="flex flex-col gap-4 rounded-md border border-line bg-paper p-4"
          >
            <div className="flex items-center justify-between gap-2">
              <h4 id="cart-checkout-heading" className="text-base font-semibold text-ink">
                Your cart ({cart.items.length})
              </h4>
              {cart.items.length > 0 ? (
                <button
                  type="button"
                  disabled={busy}
                  onClick={handleClearCart}
                  className="text-xs font-medium text-muted hover:underline"
                >
                  Clear cart
                </button>
              ) : null}
            </div>

            {cart.items.length === 0 ? (
              <p className="text-sm text-muted">
                Your cart is empty. Open any approved produce listing to add items.
              </p>
            ) : (
              <>
                <ul className="flex flex-col gap-2">
                  {cart.items.map((item) => (
                    <li
                      key={item.listing_id}
                      className="flex items-center justify-between gap-2 rounded-md border border-line bg-card px-3 py-2 text-sm"
                    >
                      <div>
                        <p className="font-semibold text-ink">{item.title}</p>
                        <p className="text-xs text-muted">
                          {item.quantity} {item.unit} ×{' '}
                          {formatMoneyMinor(item.unit_price_minor, item.currency)}
                        </p>
                      </div>
                      <div className="flex items-center gap-3">
                        <span className="font-semibold">
                          {formatMoneyMinor(item.line_total_minor, item.currency)}
                        </span>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => handleRemoveItem(item.listing_id)}
                          className="text-xs font-medium text-red-700 hover:underline"
                        >
                          Remove
                        </button>
                      </div>
                    </li>
                  ))}
                </ul>

                <p className="text-right text-sm font-semibold text-ink">
                  Subtotal: {formatMoneyMinor(cart.subtotal_minor, cart.currency)}
                </p>

                <div className="flex flex-col gap-1">
                  <label htmlFor="checkout-address" className="text-xs font-medium text-ink">
                    Delivery address <span aria-hidden="true">*</span>
                  </label>
                  {addresses.length === 0 ? (
                    <p className="text-xs text-muted">
                      No saved address yet.{' '}
                      <Link to="/profile" className="font-medium text-field underline">
                        Add a delivery address in Profile
                      </Link>{' '}
                      first.
                    </p>
                  ) : (
                    <select
                      id="checkout-address"
                      name="address_id"
                      required
                      value={selectedAddressId}
                      onChange={(e) => setSelectedAddressId(e.target.value)}
                      className="rounded-md border border-line bg-card px-3 py-2 text-sm"
                    >
                      {addresses.map((addr) => (
                        <option key={addr.id} value={addr.id}>
                          {addr.label}: {addr.line1}, {addr.city}, {addr.state}
                        </option>
                      ))}
                    </select>
                  )}
                </div>

                <button
                  type="submit"
                  disabled={busy || addresses.length === 0}
                  className="self-start rounded-md bg-field px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
                >
                  {busy ? 'Placing order…' : 'Place order (simulated payment)'}
                </button>
              </>
            )}
          </form>

          <div className="flex flex-col gap-3">
            <h4 className="text-base font-semibold text-ink">My orders</h4>
            {orders.length === 0 ? (
              <p className="rounded-md border border-dashed border-line bg-paper p-4 text-sm text-muted">
                You have not placed any orders yet.
              </p>
            ) : (
              orders.map((order) => {
                const orderBadge = ORDER_STATUS_BADGES[order.status]
                const pay = order.simulated_payment
                const payBadge = pay ? SIMULATED_PAYMENT_BADGES[pay.status] : null
                const receipt = pay ? receiptsByIntent[pay.intent_id] : undefined
                const canCancel =
                  order.status === 'pending_simulated_payment' || order.status === 'confirmed'
                const canSimulatePay = order.status === 'pending_simulated_payment' && pay !== null

                return (
                  <article
                    key={order.id}
                    className="rounded-md border border-line bg-paper p-4 text-sm"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <p className="font-semibold text-ink">
                          Order #{order.id.slice(0, 8)} ·{' '}
                          {formatMoneyMinor(order.total_minor, order.currency)}
                        </p>
                        <p className="text-xs text-muted">
                          Placed {formatOrderTimestamp(order.created_at)}
                        </p>
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        <span
                          className={`rounded-full border px-2 py-0.5 text-xs font-semibold ${orderBadge.tone}`}
                        >
                          {orderBadge.label}
                        </span>
                        {payBadge ? (
                          <span
                            className={`rounded-full border px-2 py-0.5 text-xs font-semibold ${payBadge.tone}`}
                          >
                            {payBadge.label}
                          </span>
                        ) : null}
                      </div>
                    </div>

                    <ul className="mt-2 flex flex-col gap-1 text-xs text-muted">
                      {order.lines.map((line) => (
                        <li key={line.id}>
                          <span className="font-medium text-ink">
                            {line.listing_title_snapshot}
                          </span>{' '}
                          — {line.quantity} {line.unit_snapshot} ×{' '}
                          {formatMoneyMinor(line.unit_price_minor_snapshot, line.currency)} ={' '}
                          <span className="font-medium text-ink">
                            {formatMoneyMinor(line.line_total_minor, line.currency)}
                          </span>
                        </li>
                      ))}
                    </ul>

                    {pay?.receipt_code ? (
                      <p className="mt-2 text-xs font-medium text-emerald-800 dark:text-emerald-300">
                        Simulated Receipt: {pay.receipt_code} (no real charge)
                      </p>
                    ) : null}

                    <OrderDeliveryStatusBadge orderId={order.id} />

                    {order.cancellation_reason ? (
                      <p className="mt-2 text-xs text-red-700 dark:text-red-300">
                        Cancellation reason: {order.cancellation_reason}
                      </p>
                    ) : null}

                    <div className="mt-3 flex flex-wrap items-center gap-2">
                      {canSimulatePay ? (
                        <>
                          <button
                            type="button"
                            disabled={busyOrderId === order.id}
                            onClick={() => handleSimulatePayment(order, 'succeed')}
                            className="rounded-md bg-field px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-60"
                          >
                            Simulate payment success
                          </button>
                          <button
                            type="button"
                            disabled={busyOrderId === order.id}
                            onClick={() => handleSimulatePayment(order, 'fail')}
                            className="rounded-md border border-line bg-card px-3 py-1.5 text-xs font-medium text-ink disabled:opacity-60"
                          >
                            Simulate payment failure
                          </button>
                        </>
                      ) : null}

                      {pay ? (
                        <button
                          type="button"
                          onClick={() => handleInspectReceipt(pay.intent_id)}
                          className="rounded-md border border-line bg-card px-3 py-1.5 text-xs font-medium text-ink"
                        >
                          View simulated receipt
                        </button>
                      ) : null}
                    </div>

                    {canCancel ? (
                      <div className="mt-3 flex flex-wrap items-center gap-2">
                        <label htmlFor={`cancel-reason-${order.id}`} className="sr-only">
                          Cancellation reason
                        </label>
                        <input
                          id={`cancel-reason-${order.id}`}
                          type="text"
                          value={cancelReasons[order.id] ?? ''}
                          onChange={(e) =>
                            setCancelReasons((prev) => ({
                              ...prev,
                              [order.id]: e.target.value,
                            }))
                          }
                          placeholder="Reason for cancellation (optional)"
                          className="flex-1 rounded-md border border-line bg-card px-2.5 py-1 text-xs"
                        />
                        <button
                          type="button"
                          disabled={busyOrderId === order.id}
                          onClick={() => handleCancelOrder(order)}
                          className="cursor-pointer rounded-md border border-red-300 bg-red-50 px-3 py-1 text-xs font-semibold text-red-900 disabled:opacity-60 dark:border-red-800 dark:bg-red-950/60 dark:text-red-200"
                        >
                          Cancel order
                        </button>
                      </div>
                    ) : null}

                    {receipt ? (
                      <div className="mt-3 rounded-xl border border-amber-300 bg-amber-50/75 p-3 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-100">
                        <p className="font-semibold">
                          Simulated Receipt {receipt.receipt_code ?? '(pending)'}
                        </p>
                        <p className="mt-0.5">{receipt.disclaimer_text}</p>
                        <p className="mt-1">Attempts recorded: {receipt.attempts.length}</p>
                      </div>
                    ) : null}
                  </article>
                )
              })
            )}

            {nextCursor ? (
              <button
                type="button"
                disabled={busy}
                onClick={handleLoadMore}
                className="self-start rounded-md border border-line bg-paper px-4 py-2 text-xs font-medium text-ink"
              >
                Load more orders
              </button>
            ) : null}
          </div>
        </div>
      )}
    </section>
  )
}
