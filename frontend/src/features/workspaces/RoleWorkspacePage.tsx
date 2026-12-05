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
import type { TranslationKey } from '../i18n/translations/en'
import { useLanguage } from '../i18n/useLanguage'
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
  labelKey: TranslationKey
  icon: typeof Sprout
}

interface WorkspaceConfig {
  headingKey: TranslationKey
  summaryKey: TranslationKey
  defaultTab: string
  tabs: TabDef[]
}

const WORKSPACES: Record<UserRole, WorkspaceConfig> = {
  farmer: {
    headingKey: 'ws.farmer.heading',
    summaryKey: 'ws.farmer.summary',
    defaultTab: 'listings',
    tabs: [
      { id: 'listings', labelKey: 'tab.listings', icon: Sprout },
      { id: 'prices', labelKey: 'tab.prices', icon: TrendingUp },
      { id: 'orders', labelKey: 'tab.orders', icon: Package },
      { id: 'crop-id', labelKey: 'tab.cropId', icon: Camera },
      { id: 'inbox', labelKey: 'tab.inbox', icon: Bell },
      { id: 'all', labelKey: 'tab.all', icon: LayoutGrid },
    ],
  },
  consumer: {
    headingKey: 'ws.consumer.heading',
    summaryKey: 'ws.consumer.summary',
    defaultTab: 'catalog',
    tabs: [
      { id: 'catalog', labelKey: 'tab.catalog', icon: ShoppingBag },
      { id: 'orders', labelKey: 'tab.cartOrders', icon: Package },
      { id: 'prices', labelKey: 'tab.prices', icon: TrendingUp },
      { id: 'inbox', labelKey: 'tab.inbox', icon: Bell },
      { id: 'all', labelKey: 'tab.all', icon: LayoutGrid },
    ],
  },
  admin: {
    headingKey: 'ws.admin.heading',
    summaryKey: 'ws.admin.summary',
    defaultTab: 'overview',
    tabs: [
      { id: 'overview', labelKey: 'tab.overview', icon: BarChart3 },
      { id: 'moderation', labelKey: 'tab.moderation', icon: CheckSquare },
      { id: 'pricing', labelKey: 'tab.adminPricing', icon: TrendingUp },
      { id: 'logistics', labelKey: 'tab.logistics', icon: Truck },
      { id: 'orders', labelKey: 'tab.adminOrders', icon: Package },
      { id: 'inbox', labelKey: 'tab.inbox', icon: Bell },
      { id: 'all', labelKey: 'tab.all', icon: LayoutGrid },
    ],
  },
}

export function RoleWorkspacePage({ role }: { role: UserRole }) {
  const { user } = useAuth()
  const { t, translateRole } = useLanguage()
  const [searchParams, setSearchParams] = useSearchParams()
  const config = WORKSPACES[role]

  const requestedTab = searchParams.get('tab')
  const validTabIds = new Set(config.tabs.map((tab) => tab.id))
  const activeTab =
    requestedTab && validTabIds.has(requestedTab) ? requestedTab : config.defaultTab

  function selectTab(tabId: string) {
    setSearchParams({ tab: tabId }, { replace: true })
  }

  return (
    <div className="flex flex-col gap-6">
      <section
        aria-labelledby="workspace-heading"
        className="rounded-2xl border border-line bg-card p-6 shadow-xs"
      >
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-field/12 px-2.5 py-0.5 text-xs font-semibold tracking-wide text-field-ink uppercase">
              {t('ws.portalBadge', { role: translateRole(role) })}
            </span>
            <h1 id="workspace-heading" className="mt-2 text-2xl font-bold tracking-tight text-ink sm:text-3xl">
              {t(config.headingKey)}
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-muted">{t(config.summaryKey)}</p>
          </div>

          {user ? (
            <div className="flex flex-col items-start gap-1.5 rounded-xl border border-line bg-paper px-4 py-3 text-xs sm:items-end">
              <p className="font-semibold text-ink">{user.full_name}</p>
              <p className="text-muted">{user.email}</p>
              <Link
                to="/profile"
                className="inline-flex items-center gap-1 font-semibold text-field-ink hover:underline"
              >
                <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                {t('ws.manageProfilePin')}
              </Link>
            </div>
          ) : null}
        </div>

        <div
          role="tablist"
          aria-label={`${t(config.headingKey)} sections`}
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
                className={`inline-flex cursor-pointer items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
                  isSelected
                    ? 'bg-field text-white shadow-xs'
                    : 'bg-paper text-ink/80 hover:bg-surface hover:text-ink'
                }`}
              >
                <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                {t(tab.labelKey)}
              </button>
            )
          })}
        </div>
      </section>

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
