export type ProduceUnit = 'kg' | 'g' | 'quintal' | 'bunch' | 'piece' | 'crate'

export type ListingAvailabilityStatus =
  | 'draft'
  | 'available'
  | 'paused'
  | 'sold_out'
  | 'archived'

export type ListingModerationStatus =
  | 'pending_review'
  | 'approved'
  | 'rejected'
  | 'paused_by_admin'

export interface Product {
  id: string
  slug: string
  name: string
  category: string
  default_unit: ProduceUnit
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface ProductListResponse {
  items: Product[]
}

export interface FarmerListing {
  id: string
  farmer_id: string
  product_id: string
  product_slug: string
  product_name: string
  product_category: string
  title: string
  description: string | null
  price_minor: number
  currency: string
  unit: ProduceUnit
  available_quantity: string
  reserved_quantity: string
  quality_grade: string | null
  harvest_date: string | null
  availability_status: ListingAvailabilityStatus
  moderation_status: ListingModerationStatus
  moderation_reason: string | null
  location_label: string
  media_keys: string[]
  created_at: string
  updated_at: string
}

export interface FarmerListingListResponse {
  items: FarmerListing[]
  next_cursor: string | null
}

export interface FarmerListingCreateInput {
  product_id: string
  title: string
  description?: string | null
  price_minor: number
  currency?: string
  unit: ProduceUnit
  available_quantity: string
  quality_grade?: string | null
  harvest_date?: string | null
  location_label: string
  availability_status?: 'draft' | 'available'
}

export interface FarmerListingUpdateInput {
  title?: string
  description?: string | null
  price_minor?: number
  unit?: ProduceUnit
  available_quantity?: string
  quality_grade?: string | null
  harvest_date?: string | null
  location_label?: string
  availability_status?: ListingAvailabilityStatus
}

export type PublicListingSort = '-created_at' | 'created_at' | 'price_minor' | '-price_minor'

export interface PublicListing {
  id: string
  product_id: string
  product_slug: string
  product_name: string
  product_category: string
  title: string
  description: string | null
  price_minor: number
  currency: string
  unit: ProduceUnit
  available_quantity: string
  quality_grade: string | null
  harvest_date: string | null
  location_label: string
  farmer_display_name: string
  media_keys: string[]
  created_at: string
  updated_at: string
}

export interface PublicListingListResponse {
  items: PublicListing[]
  next_cursor: string | null
}

export type AdminModerationAction = 'approve' | 'reject' | 'pause_by_admin'

export interface AdminListing extends FarmerListing {
  farmer_display_name: string
}

export interface AdminListingListResponse {
  items: AdminListing[]
  next_cursor: string | null
}
