import { AdminAnalyticsAndAuditSection } from '../analytics/AdminAnalyticsAndAuditSection'
import { FarmerAnalyticsSection } from '../analytics/FarmerAnalyticsSection'
import type { UserRole } from '../auth/types'
import { useAuth } from '../auth/useAuth'
import { CropIdentificationSection } from '../cropId/CropIdentificationSection'
import { AdminModerationSection } from '../listings/AdminModerationSection'
import { ConsumerCatalogSection } from '../listings/ConsumerCatalogSection'
import { FarmerListingsSection } from '../listings/FarmerListingsSection'
import { AdminLogisticsSection } from '../logistics/AdminLogisticsSection'
import { NotificationsInboxSection } from '../notifications/NotificationsInboxSection'
import { AdminOrdersSection } from '../orders/AdminOrdersSection'
import { ConsumerOrdersSection } from '../orders/ConsumerOrdersSection'
import { FarmerOrdersSection } from '../orders/FarmerOrdersSection'
import { AdminPricingSection } from '../pricing/AdminPricingSection'
import { MarketPricesSection } from '../pricing/MarketPricesSection'

interface WorkspaceConfig {
  heading: string
  summary: string
  upcoming: string[]
}

const WORKSPACES: Record<UserRole, WorkspaceConfig> = {
  farmer: {
    heading: 'Farmer workspace',
    summary:
      'Manage your farm profile, publish produce listings, inspect provenance-backed market prices, try crop identification, and coordinate feasible shared delivery.',
    upcoming: [
      'Farm profile & geo-ready pickup addresses (Phase 1.4)',
      'Produce catalog & listing management (Phase 2)',
      'Market price intelligence with provenance (Phase 3)',
      'Crop identification demo foundation (Phase 4)',
      'Incoming sales & shared-delivery map (Phases 5–6)',
    ],
  },
  consumer: {
    heading: 'Consumer workspace',
    summary:
      'Discover approved produce from local farmers, inspect honest price context, place orders with simulated payment, and track eligible delivery batches.',
    upcoming: [
      'Profile & delivery address book (Phase 1.4)',
      'Browse approved produce listings (Phase 2)',
      'Transparent market price provenance (Phase 3)',
      'Cart, checkout & simulated payments (Phase 5)',
      'Delivery eligibility & tracking (Phase 6)',
    ],
  },
  admin: {
    heading: 'Administrator operations',
    summary:
      'Oversee user verification, listing moderation, verified price observations, shared-delivery batch assignment, and immutable audit logs.',
    upcoming: [
      'Audited user profile overrides (Phase 1.4)',
      'Listing moderation queue (Phase 2)',
      'Audited market price ingestion (Phase 3)',
      'Service areas, dispatch map & batch assignment (Phase 6)',
      'Audit search & aggregate analytics (Phase 7)',
    ],
  },
}

export function RoleWorkspacePage({ role }: { role: UserRole }) {
  const { user } = useAuth()
  const config = WORKSPACES[role]

  return (
    <div className="flex flex-col gap-6">
      <section aria-labelledby="workspace-heading" className="rounded-lg border border-line bg-card p-6">
        <p className="text-xs font-semibold tracking-wide text-field uppercase">{role} portal</p>
        <h2 id="workspace-heading" className="mt-1 text-2xl font-semibold tracking-tight">
          {config.heading}
        </h2>
        <p className="mt-2 text-sm text-muted">{config.summary}</p>
        {user ? (
          <p className="mt-4 rounded-md bg-paper px-3 py-2 text-sm text-ink">
            Signed in as <span className="font-semibold">{user.full_name}</span> ({user.email})
          </p>
        ) : null}
      </section>

      <NotificationsInboxSection />

      {role === 'farmer' ? (
        <>
          <FarmerAnalyticsSection />
          <FarmerListingsSection />
          <FarmerOrdersSection />
          <MarketPricesSection />
          <CropIdentificationSection />
        </>
      ) : null}
      {role === 'consumer' ? (
        <>
          <ConsumerOrdersSection />
          <ConsumerCatalogSection />
          <MarketPricesSection />
        </>
      ) : null}
      {role === 'admin' ? (
        <>
          <AdminAnalyticsAndAuditSection />
          <AdminModerationSection />
          <AdminOrdersSection />
          <AdminLogisticsSection />
          <AdminPricingSection />
        </>
      ) : null}

      <section aria-labelledby="upcoming-heading" className="rounded-lg border border-line bg-card p-6">
        <h3 id="upcoming-heading" className="text-lg font-semibold">
          Included Release 1 modules for this role
        </h3>
        <ul className="mt-3 grid gap-2 sm:grid-cols-2">
          {config.upcoming.map((item) => (
            <li key={item} className="rounded-md bg-paper px-3 py-2 text-sm">
              {item}
            </li>
          ))}
        </ul>
        <p className="mt-4 text-xs text-muted">
          Core Release 1 modules (Phases 1–7) and Leaflet + OpenStreetMap pin-drop / admin dispatch
          maps (Phase 9A) are active above. External live market feeds, real payment gateways,
          external messaging, live GPS vehicle tracking, and trained AI models remain disabled
          pending explicit approval.
        </p>
      </section>
    </div>
  )
}
