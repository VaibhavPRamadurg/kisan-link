# Shared-Delivery Logistics — Transparent Feasibility Rules & Operations Policy

This document specifies the deterministic feasibility rules, state machines, capacity constraints, audit guarantees, and external integration approval gate for Kisan Link's **Phase 6** shared-delivery logistics domain.

---

## 1. Transparent 6-Rule Feasibility Engine (No Opaque Optimization Claims)

Kisan Link does **not** claim opaque route optimization. Every shared-delivery assignment (`POST /api/v1/admin/logistics/batches/{batch_id}/assign` and `/check-order`) evaluates 6 explicit rules in `backend/app/domains/logistics/eligibility.py` and returns every failing reason in plain language (`409 INELIGIBLE_FOR_SHARED_DELIVERY`):

1. **Order state:** Only orders in `confirmed`, `preparing`, or `ready_for_pickup_or_delivery` may enter a shared-delivery batch (`pending_simulated_payment`, `completed`, and `cancelled` orders are rejected).
2. **Service area match:** The target batch's `ServiceArea` must be active and match the order's `delivery_address_snapshot` (`state`, `district`, and — if configured — at least one `postal_prefixes` entry).
3. **Delivery time-window overlap:** When an order specifies `[requested_window_start_at, requested_window_end_at]`, it must overlap `[batch.window_start_at, batch.window_end_at]`.
4. **Capacity bounds:**
   - `batch.reserved_weight_kg + estimated_weight_kg <= batch.max_weight_kg`
   - `batch.assigned_orders_count + 1 <= batch.max_orders`
   - Enforced at both application and PostgreSQL `CHECK` constraint levels (`SELECT ... FOR UPDATE` on PostgreSQL during assignment).
5. **Handling compatibility:**
   - `chilled` orders require a `chilled` batch.
   - `fragile` orders require a `fragile` batch.
   - `ambient` orders fit `ambient` or `fragile` batches; `chilled` batches remain dedicated to cold-chain produce.
6. **Batch state & assignment lock:**
   - Batch must be in `planned` or `assigned` state (dispatched, completed, and cancelled batches reject new orders).
   - `delivery_assignments.order_id` is `UNIQUE`, locking each order to at most one active batch (`assigned`, `dispatched`, or `delivered`) at a time. Reassignment requires an explicit audited `unassign` first.

---

## 2. Batch & Assignment State Diagrams

```mermaid
stateDiagram-v2
    [*] --> planned: Admin schedules batch
    planned --> assigned: First eligible order assigned
    planned --> cancelled: Admin cancels
    assigned --> planned: Last order unassigned
    assigned --> dispatched: Admin dispatches (requires >= 1 order)
    assigned --> cancelled: Admin cancels (releases capacity)
    dispatched --> completed: Admin completes (marks assignments delivered)
    dispatched --> cancelled: Admin cancels
    completed --> [*]
    cancelled --> [*]
```

### Truthful Consumer & Farmer Tracking States
`GET /api/v1/orders/{order_id}/delivery` always reports an honest state without implying a confirmed route before assignment:
- `unavailable`: Order awaits simulated payment or is cancelled.
- `requested`: Confirmed order awaiting admin feasibility check and batch assignment (no batch code/window shown).
- `assigned` / `dispatched` / `delivered` / `failed` / `cancelled`: Reflects the real assignment record and batch window.

---

## 3. Reassignment, Cancellation & Audit Trail

- Every service area creation (`logistics.service_area.created`), batch creation (`logistics.batch.created`), order assignment (`logistics.assignment.assigned`), order unassignment (`logistics.assignment.unassigned`), and batch status transition (`logistics.batch.status_updated`) records an immutable `AuditEvent`.
- Unassigning an order or cancelling a batch atomically releases `reserved_weight_kg` and decrements `assigned_orders_count`.
- All 3 Phase 6 tables (`service_areas`, `delivery_batches`, `delivery_assignments`) have Supabase Row Level Security enabled with no `anon`/`authenticated` policies (ADR 0004).

---

## 4. External Maps, Routing & Delivery Partner Approval Gate

Currently, Kisan Link uses manual admin dispatch with transparent rule-based feasibility checks. **No external maps API, routing optimizer, or third-party courier/delivery partner is connected.**

Before enabling any external mapping, route-optimization, or delivery-provider integration, explicit user approval is required covering:
1. Provider, API terms/licensing, and per-call/per-delivery pricing;
2. Privacy boundaries (preventing exposure of exact farm coordinates to consumers);
3. Accuracy/evaluation criteria if any optimization claim is introduced;
4. Fallback to manual admin batching if the external service is unavailable.
