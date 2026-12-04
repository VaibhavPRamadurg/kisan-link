# Migration, Backup & Restore Guide (Release 1)

This document details the Alembic schema migration chain for Kisan Link Release 1 and the backup/restore verification procedure for Supabase managed PostgreSQL (ADR 0004).

## 1. Migration Chain Assessment (`0001` – `0008`)

Alembic maintains a single linear head (`0008_notifications`) with no branching. All revision IDs stay within PostgreSQL's `alembic_version.version_num` `VARCHAR(32)` limit.

| Order | Revision ID | File | Tables Created / Changed | Downgrade Risk |
| --- | --- | --- | --- | --- |
| 1 | `0001_baseline` | `0001_baseline.py` | Baseline revision anchor | Safe (no-op) |
| 2 | `0002_identity_and_audit` | `0002_identity_and_audit.py` | `users`, `refresh_tokens`, `user_profiles`, `addresses`, `audit_events` | **Destructive** (drops identity & audit tables) |
| 3 | `0003_products_and_listings` | `0003_products_and_listings.py` | `products`, `produce_listings`, `listing_media` | **Destructive** (drops catalog & listings) |
| 4 | `0004_price_intelligence` | `0004_price_intelligence.py` | `price_sources`, `price_observations` | **Destructive** (drops market price history) |
| 5 | `0005_crop_identification` | `0005_crop_identification.py` | `crop_identification_requests`, `crop_identification_results` | **Destructive** (drops crop-ID records) |
| 6 | `0006_orders_and_payments` | `0006_orders_and_simulated_payments.py` | `carts`, `cart_items`, `orders`, `order_items`, `payment_intents`, `payment_attempts` | **Destructive** (drops order & simulated payment history) |
| 7 | `0007_logistics_delivery` | `0007_logistics_shared_delivery.py` | `delivery_service_areas`, `delivery_batches`, `delivery_assignments`, `delivery_tracking_events` | **Destructive** (drops logistics & batch tracking) |
| 8 | `0008_notifications` | `0008_notifications.py` | `notifications`, `notification_delivery_attempts` | **Destructive** (drops notification history) |

### Migration Rules
- **Forward-only in production:** Prefer expand-and-contract forward migrations over `alembic downgrade` in production to preserve financial, order, moderation, and audit history.
- **RLS parity (ADR 0004):** Every new `public` table in Supabase PostgreSQL must have Row Level Security enabled (`ALTER TABLE public.<table> ENABLE ROW LEVEL SECURITY;`) with no `anon`/`authenticated` PostgREST policies so access flows exclusively through the FastAPI backend. All 24 `public` tables in Release 1 are verified compliant.
- **Pre-migration check:** Always run `cd backend && ../.venv/bin/alembic heads` (must output a single head) and `../.venv/bin/alembic current` before upgrading.

## 2. Backup & Point-in-Time Recovery (Supabase PostgreSQL)

Kisan Link uses Supabase managed PostgreSQL (`ap-south-1` / Mumbai).

1. **Automated Backups:** Enable Supabase daily automated backups (and Point-in-Time Recovery / PITR on Pro+ plans before serving production traffic).
2. **Pre-Release Logical Snapshot:** Before any schema migration in staging or production, capture a logical dump using `pg_dump` (with credentials supplied via environment / `.pgpass`, never committed):
   ```bash
   pg_dump "$SUPABASE_DIRECT_DATABASE_URL" --format=custom --no-owner --no-privileges \
     --file="kisan_link_pre_migration_$(date -u +%Y%m%dT%H%M%SZ).dump"
   ```
3. **Never store database dumps inside the git repository.** Store encrypted backups in restricted cloud storage with lifecycle retention policies.

## 3. Restore Verification Drill

Before production launch and quarterly thereafter, run a non-destructive restore drill into an **isolated** staging/ephemeral database (never overwrite production):

1. Provision a clean temporary PostgreSQL database (or Supabase branch database).
2. Restore the latest logical dump (`pg_restore --no-owner --no-privileges --dbname="$RESTORE_TEST_DB_URL" <backup.dump>`) or trigger a Supabase PITR clone to a new project.
3. Verify schema version:
   ```bash
   DATABASE_URL="$RESTORE_TEST_DB_URL" cd backend && ../.venv/bin/alembic current
   ```
   Confirm it reports `0008_notifications (head)`.
4. Verify table row counts (`users`, `products`, `produce_listings`, `orders`, `audit_events`) and confirm RLS is enabled on all 24 `public` tables.
5. Point a staging API instance at the restored DB and verify `GET /api/v1/health` returns `200 OK`.
6. Tear down the temporary restore-drill database after recording the drill date and outcome.
