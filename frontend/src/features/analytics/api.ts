import { requestJson } from '../../api/client'
import type {
  AdminAnalyticsSummary,
  AdminUserSummary,
  AuditEventListResponse,
  FarmerAnalyticsSummary,
} from './types'

export function fetchAdminAnalyticsSummary(): Promise<AdminAnalyticsSummary> {
  return requestJson<AdminAnalyticsSummary>('/api/v1/analytics/admin/summary', { auth: true })
}

export function fetchFarmerAnalyticsSummary(): Promise<FarmerAnalyticsSummary> {
  return requestJson<FarmerAnalyticsSummary>('/api/v1/analytics/farmer/summary', { auth: true })
}

export function listAdminUsers(): Promise<{ items: AdminUserSummary[] }> {
  return requestJson<{ items: AdminUserSummary[] }>('/api/v1/admin/users', { auth: true })
}

export function listAdminAuditEvents(params?: {
  action?: string
  target_type?: string
  limit?: number
  cursor?: string
}): Promise<AuditEventListResponse> {
  const sp = new URLSearchParams()
  if (params?.action) sp.set('action', params.action)
  if (params?.target_type) sp.set('target_type', params.target_type)
  if (params?.limit) sp.set('limit', String(params.limit))
  if (params?.cursor) sp.set('cursor', params.cursor)
  const qs = sp.toString()
  return requestJson<AuditEventListResponse>(`/api/v1/admin/audit-events${qs ? `?${qs}` : ''}`, {
    auth: true,
  })
}
