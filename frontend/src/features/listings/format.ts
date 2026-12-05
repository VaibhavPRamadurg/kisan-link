import type {
  ListingAvailabilityStatus,
  ListingModerationStatus,
  ProduceUnit,
} from './types'

export const PRODUCE_UNITS: { value: ProduceUnit; label: string }[] = [
  { value: 'kg', label: 'Kilogram (kg)' },
  { value: 'g', label: 'Gram (g)' },
  { value: 'quintal', label: 'Quintal (100 kg)' },
  { value: 'bunch', label: 'Bunch' },
  { value: 'piece', label: 'Piece' },
  { value: 'crate', label: 'Crate' },
]

export function formatMoneyMinor(priceMinor: number, currency = 'INR'): string {
  const major = priceMinor / 100
  if (currency === 'INR') {
    return `₹${major.toFixed(2)}`
  }
  return `${currency} ${major.toFixed(2)}`
}

/**
 * Convert a decimal major-unit string (e.g. "42.50") to integer minor units (4250)
 * without binary floating-point rounding drift. Returns null if invalid or <= 0.
 */
export function parseMajorToMinor(raw: string): number | null {
  const trimmed = raw.trim()
  if (!/^\d+(\.\d{1,2})?$/.test(trimmed)) {
    return null
  }
  const [wholePart, fracPart = ''] = trimmed.split('.')
  const paddedFrac = (fracPart + '00').slice(0, 2)
  const minor = Number(wholePart) * 100 + Number(paddedFrac)
  if (!Number.isSafeInteger(minor) || minor <= 0) {
    return null
  }
  return minor
}

export function formatMinorAsMajorInput(priceMinor: number): string {
  return (priceMinor / 100).toFixed(2)
}

export const AVAILABILITY_LABELS: Record<
  ListingAvailabilityStatus,
  { label: string; className: string }
> = {
  draft: { label: 'Draft', className: 'bg-line/60 text-ink' },
  available: { label: 'Available', className: 'bg-field/15 text-field-ink' },
  paused: {
    label: 'Paused by farmer',
    className: 'bg-amber-100 text-amber-900 dark:bg-amber-950/60 dark:text-amber-200',
  },
  sold_out: { label: 'Sold out', className: 'bg-line/80 text-muted' },
  archived: { label: 'Archived', className: 'bg-line text-muted' },
}

export const MODERATION_LABELS: Record<
  ListingModerationStatus,
  { label: string; className: string }
> = {
  pending_review: {
    label: 'Pending admin review',
    className: 'bg-amber-100 text-amber-900 dark:bg-amber-950/60 dark:text-amber-200',
  },
  approved: {
    label: 'Approved for consumers',
    className: 'bg-field/15 text-field-ink',
  },
  rejected: {
    label: 'Rejected by admin',
    className: 'bg-red-100 text-red-900 dark:bg-red-950/60 dark:text-red-200',
  },
  paused_by_admin: {
    label: 'Paused by admin',
    className: 'bg-red-100 text-red-900 dark:bg-red-950/60 dark:text-red-200',
  },
}
