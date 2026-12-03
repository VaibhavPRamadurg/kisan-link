import { requestJson } from '../../api/client'
import type {
  NotificationItem,
  NotificationListResponse,
  NotificationPreference,
} from './types'

export function listNotifications(params?: {
  unread_only?: boolean
  limit?: number
  cursor?: string
}): Promise<NotificationListResponse> {
  const sp = new URLSearchParams()
  if (params?.unread_only) sp.set('unread_only', 'true')
  if (params?.limit) sp.set('limit', String(params.limit))
  if (params?.cursor) sp.set('cursor', params.cursor)
  const qs = sp.toString()
  return requestJson<NotificationListResponse>(`/api/v1/notifications${qs ? `?${qs}` : ''}`, {
    auth: true,
  })
}

export function markNotificationRead(id: string): Promise<NotificationItem> {
  return requestJson<NotificationItem>(`/api/v1/notifications/${encodeURIComponent(id)}/read`, {
    method: 'POST',
    auth: true,
  })
}

export function markAllNotificationsRead(): Promise<{ marked_read: number }> {
  return requestJson<{ marked_read: number }>('/api/v1/notifications/read-all', {
    method: 'POST',
    auth: true,
  })
}

export function fetchNotificationPreferences(): Promise<NotificationPreference> {
  return requestJson<NotificationPreference>('/api/v1/notifications/preferences', {
    auth: true,
  })
}

export function updateNotificationPreferences(payload: {
  in_app_enabled?: boolean
  email_enabled?: boolean
  sms_enabled?: boolean
  muted_event_types?: string[]
}): Promise<NotificationPreference> {
  return requestJson<NotificationPreference>('/api/v1/notifications/preferences', {
    method: 'PATCH',
    body: payload,
    auth: true,
  })
}
