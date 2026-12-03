import type {
  DeliveryAssignmentStatus,
  DeliveryBatchStatus,
  HandlingRequirement,
} from './types'

export const HANDLING_LABELS: Record<HandlingRequirement, string> = {
  ambient: 'Ambient (standard)',
  chilled: 'Chilled (cold-chain)',
  fragile: 'Fragile produce',
}

export const BATCH_STATUS_BADGES: Record<DeliveryBatchStatus, { label: string; tone: string }> = {
  planned: { label: 'Planned', tone: 'border-slate-300 bg-slate-100 text-slate-900' },
  assigned: { label: 'Orders assigned', tone: 'border-sky-300 bg-sky-50 text-sky-900' },
  dispatched: { label: 'Dispatched', tone: 'border-indigo-300 bg-indigo-50 text-indigo-900' },
  completed: { label: 'Completed', tone: 'border-emerald-300 bg-emerald-50 text-emerald-900' },
  cancelled: { label: 'Cancelled', tone: 'border-red-300 bg-red-50 text-red-900' },
}

export const DELIVERY_STATUS_BADGES: Record<
  DeliveryAssignmentStatus,
  { label: string; tone: string }
> = {
  requested: {
    label: 'Shared delivery: Not yet assigned',
    tone: 'border-slate-300 bg-slate-100 text-slate-800',
  },
  eligible: {
    label: 'Shared delivery: Eligible (unassigned)',
    tone: 'border-sky-300 bg-sky-50 text-sky-900',
  },
  assigned: {
    label: 'Shared delivery: Assigned to batch',
    tone: 'border-emerald-300 bg-emerald-50 text-emerald-900',
  },
  dispatched: {
    label: 'Shared delivery: Dispatched',
    tone: 'border-indigo-300 bg-indigo-50 text-indigo-900',
  },
  delivered: {
    label: 'Shared delivery: Delivered',
    tone: 'border-emerald-400 bg-emerald-100 text-emerald-950',
  },
  failed: {
    label: 'Shared delivery: Delivery failed',
    tone: 'border-red-300 bg-red-50 text-red-900',
  },
  unavailable: {
    label: 'Shared delivery: Unavailable',
    tone: 'border-slate-300 bg-slate-100 text-slate-700',
  },
  cancelled: {
    label: 'Shared delivery: Cancelled',
    tone: 'border-red-200 bg-red-50 text-red-800',
  },
}

export function formatDeliveryWindow(startIso: string, endIso: string): string {
  const start = new Date(startIso)
  const end = new Date(endIso)
  if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) {
    return `${startIso} – ${endIso}`
  }
  const dateFmt = new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium' })
  const timeFmt = new Intl.DateTimeFormat('en-IN', { timeStyle: 'short' })
  return `${dateFmt.format(start)}, ${timeFmt.format(start)}–${timeFmt.format(end)}`
}
