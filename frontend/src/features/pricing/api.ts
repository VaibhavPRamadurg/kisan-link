import { requestJson } from '../../api/client'
import type {
  PriceObservation,
  PriceObservationCreatePayload,
  PriceSource,
  PriceSourceCreatePayload,
} from './types'

export async function listAdminPriceSources(
  activeOnly = false,
): Promise<{ items: PriceSource[] }> {
  const query = activeOnly ? '?active_only=true' : ''
  return requestJson<{ items: PriceSource[] }>(`/api/v1/admin/price-sources${query}`)
}

export async function createAdminPriceSource(
  payload: PriceSourceCreatePayload,
): Promise<PriceSource> {
  return requestJson<PriceSource>('/api/v1/admin/price-sources', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export async function createAdminPriceObservation(
  payload: PriceObservationCreatePayload,
): Promise<PriceObservation> {
  return requestJson<PriceObservation>('/api/v1/admin/price-observations', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}
