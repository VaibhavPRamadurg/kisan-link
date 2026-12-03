export interface NotificationItem {
  id: string
  event_type: string
  title: string
  body: string
  metadata_json: Record<string, unknown>
  is_read: boolean
  read_at: string | null
  created_at: string
}

export interface NotificationListResponse {
  items: NotificationItem[]
  unread_count: number
  next_cursor: string | null
}

export interface NotificationPreference {
  in_app_enabled: boolean
  email_enabled: boolean
  sms_enabled: boolean
  muted_event_types: string[]
  external_channels_note: string
}
