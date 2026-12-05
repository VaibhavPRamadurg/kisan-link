import {
  ArrowRight,
  BadgeCheck,
  Globe,
  MapPin,
  ShieldCheck,
  Sparkles,
  Sprout,
  TrendingUp,
  Truck,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { getHomePathForRole } from '../auth/roleHome'
import { useAuth } from '../auth/useAuth'
import { useLanguage } from '../i18n/useLanguage'
import { listPublicListings } from '../listings/api'
import { formatMoneyMinor } from '../listings/format'
import type { PublicListing } from '../listings/types'
import { listPublicPrices } from '../pricing/api'
import { formatObservedTimestamp } from '../pricing/format'
import type { PriceObservation } from '../pricing/types'

export function MarketplaceHomePage() {
  const { user } = useAuth()
  const { t, translateRole, translateProduct } = useLanguage()
  const [mandiPrices, setMandiPrices] = useState<PriceObservation[]>([])
  const [listings, setListings] = useState<PublicListing[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    void Promise.all([
      listPublicPrices({
        verification_status: 'verified',
        display_unit: 'kg',
        limit: 6,
      }).catch(() => ({ items: [], next_cursor: null })),
      listPublicListings({ limit: 6 }).catch(() => ({ items: [], next_cursor: null })),
    ])
      .then(([priceRes, listingRes]) => {
        if (!active) return
        setMandiPrices(priceRes.items)
        setListings(listingRes.items)
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  return (
    <div className="flex flex-col gap-8">
      {/* Hero Section */}
      <section
        aria-labelledby="hero-heading"
        className="relative overflow-hidden rounded-3xl border border-field-dark/30 bg-gradient-to-br from-[#0e3621] via-[#155233] to-[#1e6c42] px-6 py-10 text-white shadow-lg sm:px-10 sm:py-12 dark:from-[#0b2618] dark:via-[#113b25] dark:to-[#185234]"
      >
        {/* Subtle decorative warm-sunlight glow & dot texture */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 -right-24 h-72 w-72 rounded-full bg-amber-300/18 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-28 -left-20 h-72 w-72 rounded-full bg-emerald-300/12 blur-3xl"
        />

        <div className="relative z-10 grid items-center gap-8 lg:grid-cols-12">
          <div className="lg:col-span-8">
            <div className="inline-flex items-center gap-2 rounded-full border border-white/20 bg-white/10 px-3.5 py-1 text-xs font-medium text-emerald-50 backdrop-blur-sm">
              <BadgeCheck className="h-3.5 w-3.5 text-amber-300" aria-hidden="true" />
              {t('home.badge')}
            </div>

            <h1
              id="hero-heading"
              className="mt-4 text-3xl leading-[1.15] font-bold tracking-tight sm:text-4xl lg:text-[2.75rem]"
            >
              {t('home.heroTitle')}
            </h1>
            <p className="mt-3.5 max-w-2xl text-sm leading-relaxed text-emerald-50/90 sm:text-base">
              {t('home.heroSubtitle')}
            </p>

            <div className="mt-7 flex flex-wrap items-center gap-3">
              {user ? (
                <Link
                  to={getHomePathForRole(user.role)}
                  className="inline-flex items-center gap-2 rounded-xl bg-white px-5 py-2.5 text-sm font-semibold text-[#0e3621] shadow-sm transition hover:bg-amber-50"
                >
                  {t('home.openPortal', { role: translateRole(user.role) })}
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              ) : (
                <>
                  <Link
                    to="/register"
                    className="inline-flex items-center gap-2 rounded-xl bg-white px-5 py-2.5 text-sm font-semibold text-[#0e3621] shadow-sm transition hover:bg-amber-50"
                  >
                    {t('home.joinCta')}
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                  <Link
                    to="/login"
                    className="inline-flex items-center gap-2 rounded-xl border border-white/30 bg-white/10 px-5 py-2.5 text-sm font-semibold text-white backdrop-blur-sm transition hover:bg-white/20"
                  >
                    {t('nav.signIn')}
                  </Link>
                </>
              )}
              <a
                href="#live-mandi-prices"
                className="inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-sm font-medium text-emerald-100 transition hover:bg-white/10 hover:text-white"
              >
                {t('home.viewMandiRates')}
              </a>
            </div>
          </div>

          {/* Live Platform Snapshot Cards */}
          <div className="grid grid-cols-2 gap-3 lg:col-span-4">
            <div className="rounded-2xl border border-white/15 bg-white/10 p-4 backdrop-blur-md">
              <TrendingUp className="h-4 w-4 text-amber-300" aria-hidden="true" />
              <p className="font-display mt-2 text-2xl font-bold">
                {loading ? '…' : mandiPrices.length > 0 ? `${mandiPrices.length}+` : '0'}
              </p>
              <p className="mt-0.5 text-xs text-emerald-100/85">{t('home.statMandi')}</p>
            </div>

            <div className="rounded-2xl border border-white/15 bg-white/10 p-4 backdrop-blur-md">
              <Sprout className="h-4 w-4 text-emerald-300" aria-hidden="true" />
              <p className="font-display mt-2 text-2xl font-bold">
                {loading ? '…' : listings.length}
              </p>
              <p className="mt-0.5 text-xs text-emerald-100/85">{t('home.statListings')}</p>
            </div>

            <div className="rounded-2xl border border-white/15 bg-white/10 p-4 backdrop-blur-md">
              <Globe className="h-4 w-4 text-amber-200" aria-hidden="true" />
              <p className="font-display mt-2 text-2xl font-bold">5</p>
              <p className="mt-0.5 text-xs text-emerald-100/85">{t('home.statLanguages')}</p>
            </div>

            <div className="rounded-2xl border border-white/15 bg-white/10 p-4 backdrop-blur-md">
              <Truck className="h-4 w-4 text-emerald-200" aria-hidden="true" />
              <p className="font-display mt-2 text-2xl font-bold">100%</p>
              <p className="mt-0.5 text-xs text-emerald-100/85">{t('home.statDirect')}</p>
            </div>
          </div>
        </div>
      </section>

      {/* Value Pillars */}
      <section aria-label="Platform capabilities" className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-2xl border border-line bg-card p-5 shadow-xs transition hover:-translate-y-0.5 hover:border-field/40 hover:shadow-sm">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-field/12 text-field-ink">
            <TrendingUp className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="mt-3.5 text-lg font-semibold text-ink">{t('home.pillar1Title')}</h2>
          <p className="mt-1.5 text-xs leading-relaxed text-muted">{t('home.pillar1Body')}</p>
        </div>

        <div className="rounded-2xl border border-line bg-card p-5 shadow-xs transition hover:-translate-y-0.5 hover:border-clay/40 hover:shadow-sm">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-clay/12 text-clay">
            <Truck className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="mt-3.5 text-lg font-semibold text-ink">{t('home.pillar2Title')}</h2>
          <p className="mt-1.5 text-xs leading-relaxed text-muted">{t('home.pillar2Body')}</p>
        </div>

        <div className="rounded-2xl border border-line bg-card p-5 shadow-xs transition hover:-translate-y-0.5 hover:border-field/40 hover:shadow-sm">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-gold/15 text-gold">
            <ShieldCheck className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="mt-3.5 text-lg font-semibold text-ink">{t('home.pillar3Title')}</h2>
          <p className="mt-1.5 text-xs leading-relaxed text-muted">{t('home.pillar3Body')}</p>
        </div>
      </section>

      {/* Live Verified Mandi Prices */}
      <section
        id="live-mandi-prices"
        aria-labelledby="home-mandi-heading"
        className="rounded-2xl border border-line bg-card p-6 shadow-xs"
      >
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="inline-flex items-center gap-1.5 text-xs font-semibold tracking-wide text-field-ink uppercase">
              <TrendingUp className="h-3.5 w-3.5" aria-hidden="true" />
              {t('home.mandiEyebrow')}
            </p>
            <h2 id="home-mandi-heading" className="mt-1 text-2xl font-bold tracking-tight text-ink">
              {t('home.mandiHeading')}
            </h2>
          </div>
          <Link
            to={user ? `${getHomePathForRole(user.role)}?tab=prices` : '/login'}
            className="text-xs font-semibold text-field-ink hover:underline"
          >
            {t('home.mandiExplore')}
          </Link>
        </div>

        {loading ? (
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((n) => (
              <div
                key={n}
                className="h-28 animate-pulse rounded-xl border border-line bg-paper/70"
              />
            ))}
          </div>
        ) : mandiPrices.length === 0 ? (
          <div className="mt-4 rounded-xl border border-dashed border-line bg-paper p-5 text-sm text-muted">
            {t('home.mandiEmpty')}
          </div>
        ) : (
          <div className="mt-4 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3">
            {mandiPrices.map((obs) => {
              const perKgMinor =
                obs.display_unit === 'kg' && obs.display_price_minor !== null
                  ? obs.display_price_minor
                  : obs.unit === 'kg'
                    ? obs.price_minor
                    : null
              const minQtl =
                obs.input_summary && typeof obs.input_summary.min_price_inr_qtl === 'string'
                  ? obs.input_summary.min_price_inr_qtl
                  : null
              const maxQtl =
                obs.input_summary && typeof obs.input_summary.max_price_inr_qtl === 'string'
                  ? obs.input_summary.max_price_inr_qtl
                  : null

              return (
                <article
                  key={obs.id}
                  className="flex flex-col justify-between rounded-xl border border-line bg-paper/70 p-4 transition hover:-translate-y-0.5 hover:border-field/45 hover:bg-card hover:shadow-sm"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="text-base font-bold text-ink">
                        {translateProduct(obs.product_slug, obs.product_name)}
                      </h3>
                      <p className="mt-0.5 flex items-center gap-1 text-xs text-muted">
                        <MapPin className="h-3 w-3 shrink-0" aria-hidden="true" />
                        {obs.market_name}, {obs.district}
                      </p>
                    </div>
                    <span className="inline-flex items-center gap-1 rounded-full border border-emerald-300 bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200">
                      <BadgeCheck className="h-3 w-3" aria-hidden="true" />
                      {t('home.verified')}
                    </span>
                  </div>

                  <div className="mt-3.5 flex items-baseline justify-between gap-2 border-t border-line/70 pt-3">
                    <div>
                      <p className="text-xl font-bold text-field-ink">
                        {perKgMinor !== null
                          ? formatMoneyMinor(perKgMinor, obs.currency)
                          : formatMoneyMinor(obs.price_minor, obs.currency)}
                        <span className="text-xs font-normal text-muted">
                          {' '}
                          / {perKgMinor !== null ? 'kg' : obs.unit}
                        </span>
                      </p>
                      {minQtl && maxQtl ? (
                        <p className="text-[11px] text-muted">
                          {t('home.rangeQtl', { min: minQtl, max: maxQtl })}
                        </p>
                      ) : null}
                    </div>
                    <p className="text-right text-[11px] text-muted">
                      {obs.state}
                      <br />
                      {formatObservedTimestamp(obs.observed_at)}
                    </p>
                  </div>
                </article>
              )
            })}
          </div>
        )}
      </section>

      {/* Featured Approved Produce */}
      <section
        aria-labelledby="home-produce-heading"
        className="rounded-2xl border border-line bg-card p-6 shadow-xs"
      >
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="inline-flex items-center gap-1.5 text-xs font-semibold tracking-wide text-clay uppercase">
              <Sprout className="h-3.5 w-3.5" aria-hidden="true" />
              {t('home.produceEyebrow')}
            </p>
            <h2
              id="home-produce-heading"
              className="mt-1 text-2xl font-bold tracking-tight text-ink"
            >
              {t('home.produceHeading')}
            </h2>
          </div>
          <Link
            to={user ? getHomePathForRole(user.role) : '/register'}
            className="text-xs font-semibold text-field-ink hover:underline"
          >
            {user?.role === 'farmer' ? t('home.manageListings') : t('home.browseCatalog')}
          </Link>
        </div>

        {loading ? (
          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((n) => (
              <div
                key={n}
                className="h-36 animate-pulse rounded-xl border border-line bg-paper/70"
              />
            ))}
          </div>
        ) : listings.length === 0 ? (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-dashed border-line bg-paper p-6">
            <div>
              <p className="text-sm font-semibold text-ink">{t('home.produceEmptyTitle')}</p>
              <p className="mt-1 text-xs text-muted">{t('home.produceEmptyBody')}</p>
            </div>
            <Link
              to={user ? getHomePathForRole(user.role) : '/login'}
              className="inline-flex items-center gap-1.5 rounded-xl bg-field px-4 py-2 text-xs font-semibold text-white transition hover:bg-field-dark"
            >
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              {user
                ? t('home.goToPortal', { role: translateRole(user.role) })
                : t('home.signInToPublish')}
            </Link>
          </div>
        ) : (
          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {listings.map((item) => (
              <article
                key={item.id}
                className="flex flex-col justify-between rounded-xl border border-line bg-paper/65 p-4 transition hover:-translate-y-0.5 hover:border-field/45 hover:bg-card hover:shadow-sm"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded-full bg-field/12 px-2.5 py-0.5 text-[11px] font-semibold tracking-wide text-field-ink uppercase">
                      {item.product_category}
                    </span>
                    {item.quality_grade ? (
                      <span className="text-[11px] font-medium text-muted">
                        {t('home.grade')} {item.quality_grade}
                      </span>
                    ) : null}
                  </div>
                  <h3 className="mt-2.5 text-base font-bold text-ink">{item.title}</h3>
                  <p className="mt-1 text-xs text-muted">
                    {item.product_name} · {item.farmer_display_name} · {item.location_label}
                  </p>
                </div>

                <div className="mt-4 flex items-end justify-between border-t border-line/70 pt-3">
                  <div>
                    <p className="text-lg font-bold text-field-ink">
                      {formatMoneyMinor(item.price_minor, item.currency)}
                      <span className="text-xs font-normal text-muted"> / {item.unit}</span>
                    </p>
                    <p className="text-[11px] text-muted">
                      {item.available_quantity} {item.unit} {t('home.available')}
                    </p>
                  </div>
                  <Link
                    to={`/listings/${item.id}`}
                    className="inline-flex items-center gap-1 rounded-lg border border-field/35 bg-card px-3 py-1.5 text-xs font-semibold text-field-ink transition hover:bg-field hover:text-white"
                  >
                    {t('home.view')}
                    <ArrowRight className="h-3 w-3" aria-hidden="true" />
                  </Link>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
