import { requestJson } from '../../api/client'
import type {
  FarmerListing,
  FarmerListingCreateInput,
  FarmerListingListResponse,
  FarmerListingUpdateInput,
  ListingAvailabilityStatus,
  ListingModerationStatus,
  ProductListResponse,
} from './types'

export function listProducts(category?: string): Promise<ProductListResponse> {
  const params = new URLSearchParams()
  if (category) params.set('category', category)
  const qs = params.toString()
  return requestJson<ProductListResponse>(`/api/v1/products${qs ? `?${qs}` : ''}`)
}

export interface ListFarmerListingsParams {
  limit?: number
  cursor?: string | null
  availability_status?: ListingAvailabilityStatus
  moderation_status?: ListingModerationStatus
}

export function listFarmerListings(
  params: ListFarmerListingsParams = {},
): Promise<FarmerListingListResponse> {
  const qs = new URLSearchParams()
  if (params.limit !== undefined) qs.set('limit', String(params.limit))
  if (params.cursor) qs.set('cursor', params.cursor)
  if (params.availability_status) qs.set('availability_status', params.availability_status)
  if (params.moderation_status) qs.set('moderation_status', params.moderation_status)
  const suffix = qs.toString()
  return requestJson<FarmerListingListResponse>(
    `/api/v1/farmer/listings${suffix ? `?${suffix}` : ''}`,
    { auth: true },
  )
}

export function createFarmerListing(input: FarmerListingCreateInput): Promise<FarmerListing> {
  return requestJson<FarmerListing>('/api/v1/farmer/listings', {
    method: 'POST',
    body: input,
    auth: true,
  })
}

export function updateFarmerListing(
  listingId: string,
  input: FarmerListingUpdateInput,
): Promise<FarmerListing> {
  return requestJson<FarmerListing>(`/api/v1/farmer/listings/${listingId}`, {
    method: 'PATCH',
    body: input,
    auth: true,
  })
}

export function pauseFarmerListing(listingId: string): Promise<FarmerListing> {
  return requestJson<FarmerListing>(`/api/v1/farmer/listings/${listingId}/pause`, {
    method: 'POST',
    auth: true,
  })
}

export function resumeFarmerListing(listingId: string): Promise<FarmerListing> {
  return requestJson<FarmerListing>(`/api/v1/farmer/listings/${listingId}/resume`, {
    method: 'POST',
    auth: true,
  })
}
