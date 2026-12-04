import { requestJson } from '../../api/client'
import type {
  BatchDispatchMap,
  DeliveryAssignmentSummary,
  DeliveryBatch,
  DeliveryBatchStatus,
  HandlingRequirement,
  OrderDeliveryStatus,
  ServiceArea,
} from './types'

export function listAdminServiceAreas(): Promise<{ items: ServiceArea[] }> {
  return requestJson<{ items: ServiceArea[] }>('/api/v1/admin/logistics/service-areas', {
    auth: true,
  })
}

export function createAdminServiceArea(payload: {
  slug: string
  name: string
  district: string
  state: string
  postal_prefixes: string[]
}): Promise<ServiceArea> {
  return requestJson<ServiceArea>('/api/v1/admin/logistics/service-areas', {
    method: 'POST',
    body: payload,
    auth: true,
  })
}

export function listAdminDeliveryBatches(
  status?: DeliveryBatchStatus,
): Promise<{ items: DeliveryBatch[] }> {
  const qs = status ? `?status=${encodeURIComponent(status)}` : ''
  return requestJson<{ items: DeliveryBatch[] }>(`/api/v1/admin/logistics/batches${qs}`, {
    auth: true,
  })
}

export function createAdminDeliveryBatch(payload: {
  service_area_id: string
  batch_code: string
  route_label: string
  window_start_at: string
  window_end_at: string
  max_weight_kg: string
  max_orders: number
  handling_mode: HandlingRequirement
}): Promise<DeliveryBatch> {
  return requestJson<DeliveryBatch>('/api/v1/admin/logistics/batches', {
    method: 'POST',
    body: payload,
    auth: true,
  })
}

export function assignOrderToBatch(
  batchId: string,
  payload: {
    order_id: string
    estimated_weight_kg: string
    handling_requirement: HandlingRequirement
  },
): Promise<DeliveryBatch> {
  return requestJson<DeliveryBatch>(
    `/api/v1/admin/logistics/batches/${encodeURIComponent(batchId)}/assign`,
    {
      method: 'POST',
      body: payload,
      auth: true,
    },
  )
}

export function updateDeliveryBatchStatus(
  batchId: string,
  targetStatus: DeliveryBatchStatus,
  reason?: string,
): Promise<DeliveryBatch> {
  return requestJson<DeliveryBatch>(
    `/api/v1/admin/logistics/batches/${encodeURIComponent(batchId)}/status`,
    {
      method: 'POST',
      body: reason ? { target_status: targetStatus, reason } : { target_status: targetStatus },
      auth: true,
    },
  )
}

export function unassignOrderAssignment(
  assignmentId: string,
  reason: string,
): Promise<DeliveryAssignmentSummary> {
  return requestJson<DeliveryAssignmentSummary>(
    `/api/v1/admin/logistics/assignments/${encodeURIComponent(assignmentId)}/unassign`,
    {
      method: 'POST',
      body: { reason },
      auth: true,
    },
  )
}

export function fetchOrderDeliveryStatus(orderId: string): Promise<OrderDeliveryStatus> {
  return requestJson<OrderDeliveryStatus>(
    `/api/v1/orders/${encodeURIComponent(orderId)}/delivery`,
    { auth: true },
  )
}

export function fetchAdminBatchDispatchMap(batchId: string): Promise<BatchDispatchMap> {
  return requestJson<BatchDispatchMap>(
    `/api/v1/admin/logistics/batches/${encodeURIComponent(batchId)}/map`,
    { auth: true },
  )
}
