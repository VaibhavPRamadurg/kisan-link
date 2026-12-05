import { useEffect, useState } from 'react'

import { ApiError } from '../../api/client'
import { useLanguage } from '../i18n/useLanguage'
import {
  fetchNotificationPreferences,
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  updateNotificationPreferences,
} from './api'
import type { NotificationItem, NotificationPreference } from './types'

function formatTime(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return new Intl.DateTimeFormat('en-IN', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)
}

export function NotificationsInboxSection() {
  const { t } = useLanguage()
  const [items, setItems] = useState<NotificationItem[]>([])
  const [unreadCount, setUnreadCount] = useState(0)
  const [prefs, setPrefs] = useState<NotificationPreference | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    void Promise.all([listNotifications({ limit: 15 }), fetchNotificationPreferences()])
      .then(([listRes, prefRes]) => {
        if (!active) return
        setItems(listRes.items)
        setUnreadCount(listRes.unread_count)
        setPrefs(prefRes)
        setError(null)
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof ApiError ? err.message : 'Unable to load notifications.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  async function handleMarkRead(id: string) {
    setBusy(true)
    try {
      const updated = await markNotificationRead(id)
      setItems((prev) => prev.map((n) => (n.id === updated.id ? updated : n)))
      setUnreadCount((c) => Math.max(0, c - 1))
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to mark notification as read.')
    } finally {
      setBusy(false)
    }
  }

  async function handleMarkAllRead() {
    setBusy(true)
    try {
      await markAllNotificationsRead()
      setItems((prev) => prev.map((n) => ({ ...n, is_read: true })))
      setUnreadCount(0)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to mark all read.')
    } finally {
      setBusy(false)
    }
  }

  async function handleToggleInApp(enabled: boolean) {
    setBusy(true)
    try {
      const updated = await updateNotificationPreferences({ in_app_enabled: enabled })
      setPrefs(updated)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to update preferences.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <section
      aria-labelledby="notifications-inbox-heading"
      className="rounded-lg border border-line bg-card p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 id="notifications-inbox-heading" className="text-lg font-semibold text-ink">
            {t('notif.heading')} ({unreadCount})
          </h3>
          <p className="mt-1 text-xs text-muted">
            {prefs?.external_channels_note ??
              'In-app notifications are active. External email and SMS providers are disabled.'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {prefs ? (
            <label className="flex items-center gap-1.5 text-xs text-ink">
              <input
                type="checkbox"
                checked={prefs.in_app_enabled}
                disabled={busy}
                onChange={(e) => handleToggleInApp(e.target.checked)}
                className="h-4 w-4 accent-field"
              />
              <span>In-app alerts enabled</span>
            </label>
          ) : null}
          {unreadCount > 0 ? (
            <button
              type="button"
              disabled={busy}
              onClick={handleMarkAllRead}
              className="rounded-md border border-line bg-paper px-3 py-1.5 text-xs font-medium text-ink disabled:opacity-60"
            >
              {t('notif.markAllRead')}
            </button>
          ) : null}
        </div>
      </div>

      {error ? (
        <p
          role="alert"
          className="mt-3 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-xs text-red-900"
        >
          {error}
        </p>
      ) : null}

      {loading ? (
        <p className="mt-3 text-sm text-muted" role="status">
          Loading notifications…
        </p>
      ) : items.length === 0 ? (
        <p className="mt-3 rounded-md border border-dashed border-line bg-paper p-3 text-sm text-muted">
          No notifications yet.
        </p>
      ) : (
        <ul className="mt-4 flex flex-col gap-2">
          {items.map((item) => (
            <li
              key={item.id}
              className={`flex flex-wrap items-start justify-between gap-2 rounded-md border px-3 py-2.5 text-sm ${
                item.is_read ? 'border-line bg-paper' : 'border-field/40 bg-emerald-50/40'
              }`}
            >
              <div>
                <p className="font-semibold text-ink">{item.title}</p>
                <p className="mt-0.5 text-xs text-muted">{item.body}</p>
                <p className="mt-1 text-[11px] text-muted">{formatTime(item.created_at)}</p>
              </div>
              {!item.is_read ? (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleMarkRead(item.id)}
                  className="rounded border border-line bg-card px-2.5 py-1 text-xs font-medium text-ink"
                >
                  Mark read
                </button>
              ) : (
                <span className="text-xs text-muted">Read</span>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
