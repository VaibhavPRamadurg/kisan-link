import type { OrderStatus, SimulatedPaymentStatus } from './types'

export const ORDER_STATUS_BADGES: Record<OrderStatus, { label: string; tone: string }> = {
  pending_simulated_payment: {
    label: 'Awaiting simulated payment',
    tone: 'border-amber-300 bg-amber-50 text-amber-950',
  },
  confirmed: {
    label: 'Confirmed',
    tone: 'border-emerald-300 bg-emerald-50 text-emerald-900',
  },
  preparing: {
    label: 'Preparing',
    tone: 'border-sky-300 bg-sky-50 text-sky-900',
  },
  ready_for_pickup_or_delivery: {
    label: 'Ready for pickup / delivery',
    tone: 'border-indigo-300 bg-indigo-50 text-indigo-900',
  },
  completed: {
    label: 'Completed',
    tone: 'border-emerald-400 bg-emerald-100 text-emerald-950',
  },
  cancelled: {
    label: 'Cancelled',
    tone: 'border-red-300 bg-red-50 text-red-900',
  },
}

export const SIMULATED_PAYMENT_BADGES: Record<
  SimulatedPaymentStatus,
  { label: string; tone: string }
> = {
  simulated_pending: {
    label: 'Simulated payment pending',
    tone: 'border-amber-300 bg-amber-50 text-amber-950',
  },
  simulated_succeeded: {
    label: 'Simulated payment succeeded (no real charge)',
    tone: 'border-emerald-300 bg-emerald-50 text-emerald-900',
  },
  simulated_failed: {
    label: 'Simulated payment failed',
    tone: 'border-red-300 bg-red-50 text-red-900',
  },
  simulated_cancelled: {
    label: 'Simulated payment cancelled',
    tone: 'border-slate-300 bg-slate-100 text-slate-800',
  },
  simulated_refunded: {
    label: 'Simulated refund recorded',
    tone: 'border-purple-300 bg-purple-50 text-purple-950',
  },
}

export function formatOrderTimestamp(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return new Intl.DateTimeFormat('en-IN', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)
}
