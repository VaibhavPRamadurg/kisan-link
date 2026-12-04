import { requestJson } from '../../api/client'
import type { ProduceUnit } from '../listings/types'
import type {
  AgmarknetStatus,
  AgmarknetSyncPayload,
  AgmarknetSyncSummary,
  PriceObservation,
  PriceObservationCreatePayload,
  PriceObservationListResponse,
  PriceSource,
  PriceSourceCreatePayload,
  PriceVerificationStatus,
  ProductPriceSummary,
} from './types'

export async function listPublicPrices(params?: {
  product_id?: string
  market_name?: string
  district?: string
  state?: string
  verification_status?: PriceVerificationStatus
  display_unit?: ProduceUnit
  limit?: number
  cursor?: string
}): Promise<PriceObservationListResponse> {
  const sp = new URLSearchParams()
  if (params?.product_id) sp.set('product_id', params.product_id)
  if (params?.market_name) sp.set('market_name', params.market_name)
  if (params?.district) sp.set('district', params.district)
  if (params?.state) sp.set('state', params.state)
  if (params?.verification_status) sp.set('verification_status', params.verification_status)
  if (params?.display_unit) sp.set('display_unit', params.display_unit)
  if (params?.limit) sp.set('limit', String(params.limit))
  if (params?.cursor) sp.set('cursor', params.cursor)
  const qs = sp.toString()
  return requestJson<PriceObservationListResponse>(`/api/v1/prices${qs ? `?${qs}` : ''}`)
}

export async function getProductPriceSummary(
  productId: string,
  params?: {
    district?: string
    state?: string
    display_unit?: ProduceUnit
  },
): Promise<ProductPriceSummary> {
  const sp = new URLSearchParams()
  if (params?.district) sp.set('district', params.district)
  if (params?.state) sp.set('state', params.state)
  if (params?.display_unit) sp.set('display_unit', params.display_unit)
  const qs = sp.toString()
  return requestJson<ProductPriceSummary>(
    `/api/v1/prices/products/${encodeURIComponent(productId)}/summary${qs ? `?${qs}` : ''}`,
  )
}

export async function listAdminPriceSources(
  activeOnly = false,
): Promise<{ items: PriceSource[] }> {
  const query = activeOnly ? '?active_only=true' : ''
  return requestJson<{ items: PriceSource[] }>(`/api/v1/admin/price-sources${query}`, {
    auth: true,
  })
}

export async function createAdminPriceSource(
  payload: PriceSourceCreatePayload,
): Promise<PriceSource> {
  return requestJson<PriceSource>('/api/v1/admin/price-sources', {
    method: 'POST',
    body: payload,
    auth: true,
  })
}

export async function createAdminPriceObservation(
  payload: PriceObservationCreatePayload,
): Promise<PriceObservation> {
  return requestJson<PriceObservation>('/api/v1/admin/price-observations', {
    method: 'POST',
    body: payload,
    auth: true,
  })
}

export function fetchAgmarknetStatus(): Promise<AgmarknetStatus> {
  return requestJson<AgmarknetStatus>('/api/v1/admin/pricing/agmarknet-status', {
    auth: true,
  })
}

export function syncAgmarknetPrices(
  payload: AgmarknetSyncPayload,
): Promise<AgmarknetSyncSummary> {
  return requestJson<AgmarknetSyncSummary>('/api/v1/admin/pricing/sync-agmarknet', {
    method: 'POST',
    body: payload,
    auth: true,
  })
}
