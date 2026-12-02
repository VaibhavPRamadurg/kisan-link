import type {
  PriceFreshnessStatus,
  PriceSourceKind,
  PriceVerificationStatus,
} from './types'

export const SOURCE_KIND_LABELS: Record<PriceSourceKind, string> = {
  verified_observed: 'Verified observed feed',
  manual: 'Manual admin bulletin',
  estimated: 'Estimated / model-derived',
  demo: 'Demo sample data',
}

export const VERIFICATION_BADGES: Record<
  PriceVerificationStatus,
  { label: string; tone: string }
> = {
  verified: {
    label: 'Verified market price',
    tone: 'border-emerald-300 bg-emerald-50 text-emerald-900',
  },
  unverified: {
    label: 'Unverified report',
    tone: 'border-slate-300 bg-slate-100 text-slate-900',
  },
  estimated: {
    label: 'Estimated (not verified)',
    tone: 'border-amber-300 bg-amber-50 text-amber-950',
  },
  demo: {
    label: 'Demo sample (non-production)',
    tone: 'border-purple-300 bg-purple-50 text-purple-950',
  },
}

export const FRESHNESS_BADGES: Record<
  PriceFreshnessStatus,
  { label: string; tone: string }
> = {
  fresh: {
    label: 'Fresh',
    tone: 'border-emerald-200 bg-emerald-50 text-emerald-800',
  },
  stale: {
    label: 'Stale',
    tone: 'border-amber-300 bg-amber-100 text-amber-950',
  },
  unavailable: {
    label: 'Unavailable',
    tone: 'border-slate-300 bg-slate-100 text-slate-700',
  },
}

export function formatObservedTimestamp(isoString: string): string {
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) {
    return isoString
  }
  return new Intl.DateTimeFormat('en-IN', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)
}
