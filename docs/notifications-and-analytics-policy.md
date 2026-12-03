# Notifications, Admin Operations & Privacy-Aware Analytics Policy

This document defines the notification channel rules, preference enforcement, admin least-privilege boundaries, documented aggregate metric definitions, and external integration approval gates for **Phase 7**.

---

## 1. Notifications & Disabled External Channels

- **Active baseline:** `InAppNotificationProvider` delivers notifications into the recipient's owner-scoped Kisan Link inbox (`GET /api/v1/notifications`).
- **Disabled external channels:** `email` and `sms` are wired to `DisabledExternalChannelProvider`, which records `status = "provider_disabled"` in `notification_delivery_attempts` and **never** claims a message was sent externally.
- **Preference enforcement:** Every user has a `notification_preferences` row (`in_app_enabled`, `email_enabled`, `sms_enabled`, `muted_event_types`). Dispatches skip muted event types and disabled channels (`skipped_by_preference`).
- **Automated triggers:** Admin listing moderation (`approve`, `reject`, `pause_by_admin`) atomically dispatches an in-app `listing.moderated` notification to the listing's farmer.

---

## 2. Admin Operations & Least-Privilege Visibility

- **`GET /api/v1/admin/users`** exposes only operational account fields (`id`, `role`, `is_active`, `full_name`, `farm_name`, `created_at`) — never password hashes, email addresses, phone numbers, or street/GPS addresses.
- **`GET /api/v1/admin/audit-events`** provides cursor-paginated search over immutable `audit_events` (`action`, `target_type`, `actor_id`) restricted strictly to `admin` users (`403` for all other roles).

---

## 3. Documented Aggregate Analytics Metric Definitions

All analytics endpoints exclude personal contact details, individual consumer/farmer profiles, and exact coordinates. Monetary figures explicitly represent **Phase 5 simulated payments**.

### 3.1 Admin Summary (`GET /api/v1/analytics/admin/summary`)
| Metric | Definition |
| --- | --- |
| `users_by_role` | Total user account count grouped by `users.role` (`farmer`, `consumer`, `admin`). |
| `listings_by_moderation_status` | Total produce listings grouped by `listings.moderation_status`. |
| `orders_by_status` | Total orders grouped by `orders.status`. |
| `simulated_gmv_minor` | Sum of `orders.total_minor` across `confirmed`, `preparing`, `ready_for_pickup_or_delivery`, and `completed` orders (integer minor units, simulated payments only). |
| `price_observations_by_status` | Total price observations grouped by `verification_status` (`verified`, `unverified`, `estimated`, `demo`). |
| `crop_id_requests_total` | Total count of crop identification submissions. |
| `delivery_batches_by_status` | Total shared-delivery batches grouped by `delivery_batches.status`. |
| `delivery_assignments_by_status` | Total delivery assignments grouped by `delivery_assignments.status`. |

### 3.2 Farmer Summary (`GET /api/v1/analytics/farmer/summary`)
| Metric | Definition |
| --- | --- |
| `total_listings` / `approved_listings` / `pending_review_listings` | Counts of listings owned by the signed-in farmer. |
| `order_lines_count` | Total order lines referencing the farmer's listings across all statuses. |
| `confirmed_or_completed_lines_count` | Order lines belonging to orders in `confirmed`, `preparing`, `ready_for_pickup_or_delivery`, or `completed`. |
| `simulated_sales_minor` | Sum of `order_lines.line_total_minor` for the farmer's confirmed-or-later order lines (simulated payments only). |
| `total_quantity_sold` | Sum of `order_lines.quantity` across the farmer's confirmed-or-later order lines. |

---

## 4. Stop / Approval Gate

Explicit user approval is required before:
1. Connecting any external email, SMS, or push notification provider (e.g. SendGrid, Twilio, SES, FCM) or configuring a production sender identity;
2. Adding paid messaging or third-party analytics/tracking SDKs;
3. Broadening analytics collection to include personal identifiers, behavioral tracking, or cross-user profiling.
