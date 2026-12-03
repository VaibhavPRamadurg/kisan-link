import type { UserRole } from '../auth/types'

export interface AdminAnalyticsSummary {
  users_by_role: Record<string, number>
  listings_by_moderation_status: Record<string, number>
  orders_by_status: Record<string, number>
  simulated_gmv_minor: number
  currency: string
  price_observations_by_status: Record<string, number>
  crop_id_requests_total: number
  delivery_batches_by_status: Record<string, number>
  delivery_assignments_by_status: Record<string, number>
  privacy_note: string
}

export interface FarmerAnalyticsSummary {
  total_listings: number
  approved_listings: number
  pending_review_listings: number
  order_lines_count: number
  confirmed_or_completed_lines_count: number
  simulated_sales_minor: number
  total_quantity_sold: string
  currency: string
  privacy_note: string
}

export interface AdminUserSummary {
  id: string
  role: UserRole
  is_active: boolean
  full_name: string | null
  farm_name: string | null
  created_at: string
}

export interface AuditEventItem {
  id: string
  actor_id: string | null
  action: string
  target_type: string
  target_id: string
  payload_json: Record<string, unknown>
  created_at: string
}

export interface AuditEventListResponse {
  items: AuditEventItem[]
  next_cursor: string | null
}
