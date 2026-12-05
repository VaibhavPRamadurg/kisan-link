import type { OrderStatus, SimulatedPaymentStatus } from './types'

export const ORDER_STATUS_BADGES: Record<OrderStatus, { label: string; tone: string }> = {
  pending_simulated_payment: {
    label: 'Awaiting simulated payment',
    tone: 'border-amber-300 bg-amber-50 text-amber-950 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-200',
  },
  confirmed: {
    label: 'Confirmed',
    tone: 'border-emerald-300 bg-emerald-50 text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200',
  },
  preparing: {
    label: 'Preparing',
    tone: 'border-sky-300 bg-sky-50 text-sky-900 dark:border-sky-800 dark:bg-sky-950/60 dark:text-sky-200',
  },
  ready_for_pickup_or_delivery: {
    label: 'Ready for pickup / delivery',
    tone: 'border-indigo-300 bg-indigo-50 text-indigo-900 dark:border-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-200',
  },
  completed: {
    label: 'Completed',
    tone: 'border-emerald-400 bg-emerald-100 text-emerald-950 dark:border-emerald-700 dark:bg-emerald-900/60 dark:text-emerald-100',
  },
  cancelled: {
    label: 'Cancelled',
    tone: 'border-red-300 bg-red-50 text-red-900 dark:border-red-800 dark:bg-red-950/60 dark:text-red-200',
  },
}

export const SIMULATED_PAYMENT_BADGES: Record<
  SimulatedPaymentStatus,
  { label: string; tone: string }
> = {
  simulated_pending: {
    label: 'Simulated payment pending',
    tone: 'border-amber-300 bg-amber-50 text-amber-950 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-200',
  },
  simulated_succeeded: {
    label: 'Simulated payment succeeded (no real charge)',
    tone: 'border-emerald-300 bg-emerald-50 text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200',
  },
  simulated_failed: {
    label: 'Simulated payment failed',
    tone: 'border-red-300 bg-red-50 text-red-900 dark:border-red-800 dark:bg-red-950/60 dark:text-red-200',
  },
  simulated_cancelled: {
    label: 'Simulated payment cancelled',
    tone: 'border-slate-300 bg-slate-100 text-slate-800 dark:border-slate-700 dark:bg-slate-800/70 dark:text-slate-200',
  },
  simulated_refunded: {
    label: 'Simulated refund recorded',
    tone: 'border-purple-300 bg-purple-50 text-purple-950 dark:border-purple-800 dark:bg-purple-950/60 dark:text-purple-200',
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
