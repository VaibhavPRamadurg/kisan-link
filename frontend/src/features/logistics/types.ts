export type HandlingRequirement = 'ambient' | 'chilled' | 'fragile'

export type DeliveryBatchStatus = 'planned' | 'assigned' | 'dispatched' | 'completed' | 'cancelled'

export type DeliveryAssignmentStatus =
  | 'requested'
  | 'eligible'
  | 'assigned'
  | 'dispatched'
  | 'delivered'
  | 'failed'
  | 'unavailable'
  | 'cancelled'

export interface ServiceArea {
  id: string
  slug: string
  name: string
  district: string
  state: string
  postal_prefixes: string[]
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface DeliveryAssignmentSummary {
  id: string
  order_id: string
  batch_id: string | null
  status: DeliveryAssignmentStatus
  estimated_weight_kg: string
  handling_requirement: HandlingRequirement
  requested_window_start_at: string | null
  requested_window_end_at: string | null
  eligibility_reasons: string[]
  status_notes: string | null
  created_at: string
  updated_at: string
}

export interface DeliveryBatch {
  id: string
  service_area_id: string
  service_area_name: string
  service_area_district: string
  service_area_state: string
  batch_code: string
  route_label: string
  window_start_at: string
  window_end_at: string
  max_weight_kg: string
  reserved_weight_kg: string
  max_orders: number
  assigned_orders_count: number
  handling_mode: HandlingRequirement
  status: DeliveryBatchStatus
  assignments: DeliveryAssignmentSummary[]
  created_at: string
  updated_at: string
}

export interface OrderDeliveryStatus {
  order_id: string
  status: DeliveryAssignmentStatus
  status_summary: string
  assignment_id: string | null
  batch_id: string | null
  batch_code: string | null
  route_label: string | null
  window_start_at: string | null
  window_end_at: string | null
  handling_requirement: HandlingRequirement | null
  estimated_weight_kg: string | null
  eligibility_reasons: string[]
  status_notes: string | null
  updated_at: string | null
}

export interface BatchMapStop {
  stop_type: 'pickup' | 'dropoff'
  stop_id: string
  label: string
  area_summary: string
  latitude: number | null
  longitude: number | null
  has_coordinates: boolean
  related_order_ids: string[]
  estimated_weight_kg: string | null
}

export interface BatchDispatchMap {
  batch_id: string
  batch_code: string
  route_label: string
  service_area_name: string
  service_area_district: string
  service_area_state: string
  status: DeliveryBatchStatus
  pickup_stops: BatchMapStop[]
  dropoff_stops: BatchMapStop[]
  mapped_stops_count: number
  unmapped_stops_count: number
  is_live_tracking: boolean
  coordinate_source_note: string
}
