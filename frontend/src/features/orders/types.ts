import type { ProduceUnit } from '../listings/types'

export type OrderStatus =
  | 'pending_simulated_payment'
  | 'confirmed'
  | 'preparing'
  | 'ready_for_pickup_or_delivery'
  | 'completed'
  | 'cancelled'

export type SimulatedPaymentStatus =
  | 'simulated_pending'
  | 'simulated_succeeded'
  | 'simulated_failed'
  | 'simulated_cancelled'
  | 'simulated_refunded'

export interface CartItem {
  listing_id: string
  title: string
  product_name: string
  unit: ProduceUnit
  unit_price_minor: number
  currency: string
  quantity: string
  line_total_minor: number
  available_quantity: string
  is_eligible: boolean
  location_label: string
}

export interface Cart {
  items: CartItem[]
  subtotal_minor: number
  currency: string
}

export interface OrderLine {
  id: string
  listing_id: string
  farmer_id: string
  product_id: string
  listing_title_snapshot: string
  product_name_snapshot: string
  unit_snapshot: ProduceUnit
  unit_price_minor_snapshot: number
  quantity: string
  line_total_minor: number
  currency: string
}

export interface SimulatedPaymentSummary {
  intent_id: string
  status: SimulatedPaymentStatus
  is_simulated: boolean
  amount_minor: number
  currency: string
  receipt_code: string | null
  disclaimer_text: string
}

export interface OrderRecord {
  id: string
  consumer_id: string
  idempotency_key: string
  status: OrderStatus
  currency: string
  subtotal_minor: number
  total_minor: number
  delivery_address_snapshot: {
    label?: string
    line1?: string
    line2?: string | null
    city?: string
    district?: string
    state?: string
    postal_code?: string
  }
  cancellation_reason: string | null
  cancelled_at: string | null
  created_at: string
  updated_at: string
  lines: OrderLine[]
  simulated_payment: SimulatedPaymentSummary | null
}

export interface OrderListResponse {
  items: OrderRecord[]
  next_cursor: string | null
}

export interface SimulatedPaymentAttempt {
  id: string
  outcome: SimulatedPaymentStatus
  is_simulated: boolean
  failure_reason: string | null
  created_at: string
}

export interface SimulatedPaymentReceipt {
  intent_id: string
  order_id: string
  order_status: OrderStatus
  status: SimulatedPaymentStatus
  is_simulated: boolean
  amount_minor: number
  currency: string
  receipt_code: string | null
  disclaimer_text: string
  created_at: string
  updated_at: string
  attempts: SimulatedPaymentAttempt[]
}
