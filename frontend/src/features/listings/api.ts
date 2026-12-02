import { requestJson } from '../../api/client'
import type {
  AdminListing,
  AdminListingListResponse,
  AdminModerationAction,
  FarmerListing,
  FarmerListingCreateInput,
  FarmerListingListResponse,
  FarmerListingUpdateInput,
  ListingAvailabilityStatus,
  ListingModerationStatus,
  ProduceUnit,
  ProductListResponse,
  PublicListing,
  PublicListingListResponse,
  PublicListingSort,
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

export interface ListPublicListingsParams {
  limit?: number
  cursor?: string | null
  product_id?: string
  category?: string
  unit?: ProduceUnit
  min_price_minor?: number
  max_price_minor?: number
  q?: string
  sort?: PublicListingSort
}

export function listPublicListings(
  params: ListPublicListingsParams = {},
): Promise<PublicListingListResponse> {
  const qs = new URLSearchParams()
  if (params.limit !== undefined) qs.set('limit', String(params.limit))
  if (params.cursor) qs.set('cursor', params.cursor)
  if (params.product_id) qs.set('product_id', params.product_id)
  if (params.category) qs.set('category', params.category)
  if (params.unit) qs.set('unit', params.unit)
  if (params.min_price_minor !== undefined) {
    qs.set('min_price_minor', String(params.min_price_minor))
  }
  if (params.max_price_minor !== undefined) {
    qs.set('max_price_minor', String(params.max_price_minor))
  }
  if (params.q && params.q.trim()) qs.set('q', params.q.trim())
  if (params.sort) qs.set('sort', params.sort)
  const suffix = qs.toString()
  return requestJson<PublicListingListResponse>(`/api/v1/listings${suffix ? `?${suffix}` : ''}`)
}

export function getPublicListing(listingId: string): Promise<PublicListing> {
  return requestJson<PublicListing>(`/api/v1/listings/${listingId}`)
}

export interface ListAdminListingsParams {
  limit?: number
  cursor?: string | null
  moderation_status?: ListingModerationStatus
  availability_status?: ListingAvailabilityStatus
}

export function listAdminListings(
  params: ListAdminListingsParams = {},
): Promise<AdminListingListResponse> {
  const qs = new URLSearchParams()
  if (params.limit !== undefined) qs.set('limit', String(params.limit))
  if (params.cursor) qs.set('cursor', params.cursor)
  if (params.moderation_status) qs.set('moderation_status', params.moderation_status)
  if (params.availability_status) qs.set('availability_status', params.availability_status)
  const suffix = qs.toString()
  return requestJson<AdminListingListResponse>(
    `/api/v1/admin/listings${suffix ? `?${suffix}` : ''}`,
    { auth: true },
  )
}

export function moderateAdminListing(
  listingId: string,
  action: AdminModerationAction,
  reason?: string,
): Promise<AdminListing> {
  return requestJson<AdminListing>(`/api/v1/admin/listings/${listingId}/moderate`, {
    method: 'POST',
    body: { action, reason: reason || null },
    auth: true,
  })
}
