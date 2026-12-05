import {
  BarChart3,
  Bell,
  Camera,
  CheckSquare,
  LayoutGrid,
  MapPin,
  Package,
  ShoppingBag,
  Sprout,
  TrendingUp,
  Truck,
} from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'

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

interface TabDef {
  id: string
  label: string
  icon: typeof Sprout
}

interface WorkspaceConfig {
  heading: string
  summary: string
  defaultTab: string
  tabs: TabDef[]
}

const WORKSPACES: Record<UserRole, WorkspaceConfig> = {
  farmer: {
    heading: 'Farmer Portal',
    summary:
      'Publish produce with verified Agmarknet mandi benchmarks, fulfill consumer orders, and test AI crop identification.',
    defaultTab: 'listings',
    tabs: [
      { id: 'listings', label: 'Listings & Overview', icon: Sprout },
      { id: 'prices', label: 'Live Mandi Prices', icon: TrendingUp },
      { id: 'orders', label: 'Incoming Orders', icon: Package },
      { id: 'crop-id', label: 'Crop AI Scanner', icon: Camera },
      { id: 'inbox', label: 'Inbox', icon: Bell },
      { id: 'all', label: 'All Views', icon: LayoutGrid },
    ],
  },
  consumer: {
    heading: 'Consumer Marketplace',
    summary:
      'Browse admin-approved local produce, compare against real Agmarknet mandi rates, and track orders & shared delivery.',
    defaultTab: 'catalog',
    tabs: [
      { id: 'catalog', label: 'Browse Produce', icon: ShoppingBag },
      { id: 'orders', label: 'Cart & Orders', icon: Package },
      { id: 'prices', label: 'Live Mandi Prices', icon: TrendingUp },
      { id: 'inbox', label: 'Inbox', icon: Bell },
      { id: 'all', label: 'All Views', icon: LayoutGrid },
    ],
  },
  admin: {
    heading: 'Administrator Operations',
    summary:
      'Sync daily Agmarknet mandi prices, moderate listings, coordinate OpenStreetMap shared delivery, and review immutable audit trails.',
    defaultTab: 'overview',
    tabs: [
      { id: 'overview', label: 'Analytics & Audit', icon: BarChart3 },
      { id: 'moderation', label: 'Moderation', icon: CheckSquare },
      { id: 'pricing', label: 'Mandi Prices & Sync', icon: TrendingUp },
      { id: 'logistics', label: 'Delivery & Map', icon: Truck },
      { id: 'orders', label: 'Orders', icon: Package },
      { id: 'inbox', label: 'Inbox', icon: Bell },
      { id: 'all', label: 'All Views', icon: LayoutGrid },
    ],
  },
}

export function RoleWorkspacePage({ role }: { role: UserRole }) {
  const { user } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()
  const config = WORKSPACES[role]

  const requestedTab = searchParams.get('tab')
  const validTabIds = new Set(config.tabs.map((t) => t.id))
  const activeTab =
    requestedTab && validTabIds.has(requestedTab) ? requestedTab : config.defaultTab

  function selectTab(tabId: string) {
    setSearchParams({ tab: tabId }, { replace: true })
  }

  return (
    <div className="flex flex-col gap-6">
      {/* Role Header Card */}
      <section
        aria-labelledby="workspace-heading"
        className="rounded-2xl border border-line bg-card p-6 shadow-xs"
      >
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-field/10 px-2.5 py-0.5 text-xs font-semibold uppercase tracking-wide text-field-dark">
              {role} portal
            </span>
            <h1 id="workspace-heading" className="mt-2 text-2xl font-bold tracking-tight text-ink">
              {config.heading}
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-muted">{config.summary}</p>
          </div>

          {user ? (
            <div className="flex flex-col items-start gap-2 rounded-xl border border-line bg-paper px-4 py-3 text-xs sm:items-end">
              <p className="font-semibold text-ink">{user.full_name}</p>
              <p className="text-muted">{user.email}</p>
              <Link
                to="/profile"
                className="inline-flex items-center gap-1 font-semibold text-field hover:underline"
              >
                <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                Manage profile &amp; map pin
              </Link>
            </div>
          ) : null}
        </div>

        {/* Accessible Role Tabs */}
        <div
          role="tablist"
          aria-label={`${config.heading} sections`}
          className="mt-5 flex flex-wrap gap-1.5 border-t border-line pt-4"
        >
          {config.tabs.map((tab) => {
            const Icon = tab.icon
            const isSelected = activeTab === tab.id
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={isSelected}
                onClick={() => selectTab(tab.id)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
                  isSelected
                    ? 'bg-field text-white shadow-xs'
                    : 'bg-paper text-ink/80 hover:bg-line/50 hover:text-ink'
                }`}
              >
                <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                {tab.label}
              </button>
            )
          })}
        </div>
      </section>

      {/* Active Role Tab Panel */}
      <div role="tabpanel" className="flex flex-col gap-6">
        {role === 'farmer' ? (
          <>
            {(activeTab === 'listings' || activeTab === 'all') && (
              <>
                <FarmerAnalyticsSection />
                <FarmerListingsSection />
              </>
            )}
            {(activeTab === 'prices' || activeTab === 'all') && <MarketPricesSection />}
            {(activeTab === 'orders' || activeTab === 'all') && <FarmerOrdersSection />}
            {(activeTab === 'crop-id' || activeTab === 'all') && <CropIdentificationSection />}
            {(activeTab === 'inbox' || activeTab === 'all') && <NotificationsInboxSection />}
          </>
        ) : null}

        {role === 'consumer' ? (
          <>
            {(activeTab === 'catalog' || activeTab === 'all') && <ConsumerCatalogSection />}
            {(activeTab === 'orders' || activeTab === 'all') && <ConsumerOrdersSection />}
            {(activeTab === 'prices' || activeTab === 'all') && <MarketPricesSection />}
            {(activeTab === 'inbox' || activeTab === 'all') && <NotificationsInboxSection />}
          </>
        ) : null}

        {role === 'admin' ? (
          <>
            {(activeTab === 'overview' || activeTab === 'all') && <AdminAnalyticsAndAuditSection />}
            {(activeTab === 'moderation' || activeTab === 'all') && <AdminModerationSection />}
            {(activeTab === 'pricing' || activeTab === 'all') && <AdminPricingSection />}
            {(activeTab === 'logistics' || activeTab === 'all') && <AdminLogisticsSection />}
            {(activeTab === 'orders' || activeTab === 'all') && <AdminOrdersSection />}
            {(activeTab === 'inbox' || activeTab === 'all') && <NotificationsInboxSection />}
          </>
        ) : null}
      </div>
    </div>
  )
}
