# Cart, Orders & Simulated Payments — State Machines & Operational Policy

This document specifies the lifecycle state machines, inventory reservation/restock rules, idempotency guarantees, retention policy, and real-gateway approval gate for Kisan Link's **Phase 5** order & simulated payment workflows.

---

## 1. Order Lifecycle State Diagram (`OrderStatus`)

```mermaid
stateDiagram-v2
    [*] --> pending_simulated_payment: Consumer transactional checkout (stock reserved)
    pending_simulated_payment --> confirmed: Simulated payment succeeded (reserved stock committed)
    pending_simulated_payment --> cancelled: Consumer or Admin cancels (reserved stock released)
    confirmed --> preparing: Farmer or Admin starts preparing
    confirmed --> cancelled: Consumer or Admin cancels (stock restocked, simulated refund)
    preparing --> ready_for_pickup_or_delivery: Farmer or Admin marks ready
    preparing --> cancelled: Admin override only (reason required, stock restocked, simulated refund)
    ready_for_pickup_or_delivery --> completed: Farmer or Admin marks completed
    ready_for_pickup_or_delivery --> cancelled: Admin override only (reason required, stock restocked, simulated refund)
    completed --> [*]
    cancelled --> [*]
```

### Role Transition Matrix
| Transition | Consumer | Farmer (owns line) | Admin |
| --- | :---: | :---: | :---: |
| `pending_simulated_payment` → `confirmed` | Via simulated payment confirm | No | Via simulated payment confirm |
| `confirmed` → `preparing` → `ready_for_pickup_or_delivery` → `completed` | `403` | Yes | Yes |
| `pending_simulated_payment` / `confirmed` → `cancelled` | Yes (with reason) | `403` | Yes (with reason) |
| `preparing` / `ready_for_pickup_or_delivery` → `cancelled` | `403` | `403` | Yes (with reason) |
| `completed` / `cancelled` → any state | `409` | `409` | `409` |

---

## 2. Simulated Payment State Diagram (`SimulatedPaymentStatus`)

```mermaid
stateDiagram-v2
    [*] --> simulated_pending: Created atomically at checkout
    simulated_pending --> simulated_succeeded: Simulate success (SIM-RCPT issued)
    simulated_pending --> simulated_failed: Simulate failure (order stays retryable)
    simulated_pending --> simulated_cancelled: Order cancelled before confirmation
    simulated_failed --> simulated_succeeded: Retry simulated success (SIM-RCPT issued)
    simulated_failed --> simulated_failed: Retry simulated failure
    simulated_failed --> simulated_cancelled: Order cancelled after failure
    simulated_succeeded --> simulated_refunded: Order cancelled after confirmation
    simulated_cancelled --> [*]
    simulated_refunded --> [*]
```

### Non-Negotiable Simulated Payment Invariants
- Every `simulated_payment_intents` and `simulated_payment_attempts` row enforces `is_simulated = true` via PostgreSQL `CHECK` constraint.
- **No real funds move.** Receipt codes use the unmistakable `SIM-RCPT-...` prefix and every response/UI banner states *"SIMULATED PAYMENT ONLY — No real money is charged or transferred."*
- **Zero payment credentials:** `SimulatedPaymentConfirmRequest` uses `extra="forbid"`, rejecting any request containing card numbers, CVV, UPI IDs, or bank details with HTTP `422`.
- Completed (`simulated_succeeded`), cancelled (`simulated_cancelled`), and refunded (`simulated_refunded`) payments can never silently revert to pending or failed.

---

## 3. Transactional Checkout, Idempotency & Inventory Strategy

1. **Idempotency:** `orders` enforces `UNIQUE (consumer_id, idempotency_key)`. Re-submitting `POST /api/v1/orders/checkout` with the same key returns the existing order without double-reserving inventory.
2. **Overselling prevention:** Inside one database transaction, `ListingInventory` rows are locked in deterministic `listing_id` order (`SELECT ... FOR UPDATE` on PostgreSQL) and checked against `available_quantity >= requested_quantity` + listing eligibility (`approved`, `available`, active product). Insufficient stock raises `409 CONFLICT` and rolls back the entire checkout.
3. **Reservation & deduction:**
   - **On checkout:** `available_quantity -= qty`, `reserved_quantity += qty`.
   - **On `simulated_succeeded`:** `reserved_quantity -= qty` (committed deduction).
   - **On cancellation from `pending_simulated_payment`:** `reserved_quantity -= qty`, `available_quantity += qty`.
   - **On cancellation from `confirmed` / `preparing` / `ready_for_pickup_or_delivery`:** `available_quantity += qty` and payment transitions to `simulated_refunded`.
4. **Immutable snapshots:** `order_lines` stores `listing_title_snapshot`, `product_name_snapshot`, `unit_snapshot`, `unit_price_minor_snapshot`, `quantity`, and `line_total_minor` (exact `Decimal` `ROUND_HALF_UP`). `orders` stores `delivery_address_snapshot`. Subsequent edits to a listing or address never alter historical orders.

---

## 4. Data Retention & Audit Policy

- Orders, order lines, simulated payment intents, simulated payment attempts, and `audit_events` (`order.created`, `simulated_payment.confirmed`, `order.status_transitioned`, `order.cancelled`) are **never hard-deleted** via application APIs.
- All 6 Phase 5 tables in `public` have Supabase Row Level Security enabled with no `anon`/`authenticated` policies (ADR 0004).

---

## 5. Real Payment Gateway Approval Gate

A real payment gateway (UPI/cards/netbanking via Razorpay, Stripe, Cashfree, etc.) is **strictly out of scope** for Phase 5. Introducing real payments requires a separate explicitly approved security & integration phase covering PCI/tokenization boundaries, webhook signature verification, idempotent reconciliation, refund/dispute workflows, regulatory compliance, and penetration testing.
