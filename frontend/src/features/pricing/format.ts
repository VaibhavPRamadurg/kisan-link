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
    tone: 'border-emerald-300 bg-emerald-50 text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200',
  },
  unverified: {
    label: 'Unverified report',
    tone: 'border-slate-300 bg-slate-100 text-slate-900 dark:border-slate-700 dark:bg-slate-800/70 dark:text-slate-200',
  },
  estimated: {
    label: 'Estimated (not verified)',
    tone: 'border-amber-300 bg-amber-50 text-amber-950 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-200',
  },
  demo: {
    label: 'Sample data (preview)',
    tone: 'border-purple-300 bg-purple-50 text-purple-950 dark:border-purple-800 dark:bg-purple-950/60 dark:text-purple-200',
  },
}

export const FRESHNESS_BADGES: Record<
  PriceFreshnessStatus,
  { label: string; tone: string }
> = {
  fresh: {
    label: 'Fresh',
    tone: 'border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-800/80 dark:bg-emerald-950/50 dark:text-emerald-300',
  },
  stale: {
    label: 'Stale',
    tone: 'border-amber-300 bg-amber-100 text-amber-950 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-200',
  },
  unavailable: {
    label: 'Unavailable',
    tone: 'border-slate-300 bg-slate-100 text-slate-700 dark:border-slate-700 dark:bg-slate-800/70 dark:text-slate-300',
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
