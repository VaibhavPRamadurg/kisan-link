import type { ProduceUnit } from '../listings/types'

export type PriceSourceKind = 'verified_observed' | 'manual' | 'estimated' | 'demo'

export type PriceVerificationStatus = 'verified' | 'unverified' | 'estimated' | 'demo'

export type PriceFreshnessStatus = 'fresh' | 'stale' | 'unavailable'

export interface PriceSource {
  id: string
  slug: string
  name: string
  source_kind: PriceSourceKind
  description: string | null
  attribution_url: string | null
  default_stale_after_hours: number
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface PriceSourceCreatePayload {
  slug: string
  name: string
  source_kind: PriceSourceKind
  description?: string
  attribution_url?: string
  default_stale_after_hours?: number
}

export interface PriceObservation {
  id: string
  product_id: string
  product_slug: string
  product_name: string
  source_id: string
  source_slug: string
  source_name: string
  source_kind: PriceSourceKind
  verification_status: PriceVerificationStatus
  freshness_status: PriceFreshnessStatus
  age_hours: string
  price_minor: number
  currency: string
  unit: ProduceUnit
  display_price_minor: number | null
  display_unit: ProduceUnit | null
  market_name: string
  district: string
  state: string
  observed_at: string
  stale_after_hours: number
  estimate_method: string | null
  estimate_version: string | null
  confidence_score: string | null
  input_summary: Record<string, unknown> | null
  notes: string | null
  created_at: string
}

export interface PriceObservationListResponse {
  items: PriceObservation[]
  next_cursor: string | null
}

export interface ProductPriceSummary {
  product_id: string
  product_slug: string
  product_name: string
  default_unit: ProduceUnit
  overall_status: PriceFreshnessStatus
  availability_note: string
  latest_verified: PriceObservation | null
  latest_estimate: PriceObservation | null
  latest_unverified_or_demo: PriceObservation | null
  total_observations: number
}

export interface PriceObservationCreatePayload {
  product_id: string
  source_id: string
  verification_status: PriceVerificationStatus
  price_minor: number
  currency?: string
  unit: ProduceUnit
  market_name: string
  district: string
  state: string
  observed_at: string
  stale_after_hours?: number
  estimate_method?: string
  estimate_version?: string
  confidence_score?: string
  input_summary?: Record<string, unknown>
  notes?: string
}

export interface AgmarknetStatus {
  is_configured: boolean
  resource_id: string
  source_name: string
  attribution_url: string
}

export interface AgmarknetSyncPayload {
  state?: string
  district?: string
  commodity?: string
  limit?: number
}

export interface AgmarknetSyncSummary {
  source_id: string
  source_name: string
  fetched_records: number
  matched_records: number
  inserted_observations: number
  skipped_duplicates: number
  skipped_invalid: number
  unmatched_commodities: string[]
  synced_at: string
}
