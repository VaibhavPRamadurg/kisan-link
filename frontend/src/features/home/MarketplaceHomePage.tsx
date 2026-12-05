import {
  ArrowRight,
  BadgeCheck,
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
import { listPublicListings } from '../listings/api'
import { formatMoneyMinor } from '../listings/format'
import type { PublicListing } from '../listings/types'
import { listPublicPrices } from '../pricing/api'
import { formatObservedTimestamp } from '../pricing/format'
import type { PriceObservation } from '../pricing/types'

export function MarketplaceHomePage() {
  const { user } = useAuth()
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
        className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-field-dark via-field to-emerald-800 px-6 py-10 text-white shadow-md sm:px-10 sm:py-12"
      >
        <div className="relative z-10 max-w-3xl">
          <div className="inline-flex items-center gap-2 rounded-full border border-white/20 bg-white/10 px-3 py-1 text-xs font-medium backdrop-blur-sm">
            <BadgeCheck className="h-3.5 w-3.5 text-emerald-200" aria-hidden="true" />
            Powered by Official Govt. of India Agmarknet Mandi Data
          </div>

          <h1
            id="hero-heading"
            className="mt-4 text-3xl font-bold tracking-tight sm:text-4xl lg:text-[2.6rem] lg:leading-tight"
          >
            Fair farm-gate pricing, verified mandi intelligence &amp; shared delivery.
          </h1>
          <p className="mt-3 max-w-2xl text-sm text-emerald-50/90 sm:text-base">
            Kisan Link connects local farmers directly with consumers — pairing real daily wholesale
            mandi benchmarks with transparent feasibility-checked shared delivery routes.
          </p>

          <div className="mt-6 flex flex-wrap items-center gap-3">
            {user ? (
              <Link
                to={getHomePathForRole(user.role)}
                className="inline-flex items-center gap-2 rounded-lg bg-white px-5 py-2.5 text-sm font-semibold text-field-dark shadow-sm transition hover:bg-emerald-50"
              >
                Open {user.role} portal
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            ) : (
              <>
                <Link
                  to="/register"
                  className="inline-flex items-center gap-2 rounded-lg bg-white px-5 py-2.5 text-sm font-semibold text-field-dark shadow-sm transition hover:bg-emerald-50"
                >
                  Join as Farmer or Consumer
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
                <Link
                  to="/login"
                  className="inline-flex items-center gap-2 rounded-lg border border-white/30 bg-white/10 px-5 py-2.5 text-sm font-semibold text-white backdrop-blur-sm transition hover:bg-white/20"
                >
                  Sign in
                </Link>
              </>
            )}
            <a
              href="#live-mandi-prices"
              className="inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium text-emerald-100 hover:text-white hover:underline"
            >
              View live mandi rates
            </a>
          </div>
        </div>
      </section>

      {/* Value Pillars */}
      <section aria-label="Platform capabilities" className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-xl border border-line bg-card p-5 shadow-xs">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-50 text-field">
            <TrendingUp className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="mt-3 text-base font-semibold text-ink">Verified Mandi Provenance</h2>
          <p className="mt-1 text-xs leading-relaxed text-muted">
            Real daily wholesale rates from Agmarknet (data.gov.in) normalized from ₹/quintal to
            ₹/kg with explicit freshness, source, and min–max ranges.
          </p>
        </div>

        <div className="rounded-xl border border-line bg-card p-5 shadow-xs">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-amber-50 text-clay">
            <Truck className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="mt-3 text-base font-semibold text-ink">Feasible Shared Delivery</h2>
          <p className="mt-1 text-xs leading-relaxed text-muted">
            Orders join shared batches only after passing 6 transparent capacity, window, handling,
            and service-area checks — mapped on OpenStreetMap for admin dispatch.
          </p>
        </div>

        <div className="rounded-xl border border-line bg-card p-5 shadow-xs">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-50 text-field">
            <ShieldCheck className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="mt-3 text-base font-semibold text-ink">Honest &amp; Privacy-First</h2>
          <p className="mt-1 text-xs leading-relaxed text-muted">
            Exact farm pickup pins stay private to admins, payments are clearly labelled as
            simulated, and crop AI outputs disclose model provenance without unverified diagnosis.
          </p>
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
            <p className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-field">
              <TrendingUp className="h-3.5 w-3.5" aria-hidden="true" />
              Live Wholesale Benchmark
            </p>
            <h2 id="home-mandi-heading" className="mt-1 text-xl font-bold tracking-tight text-ink">
              Verified Mandi Prices Today
            </h2>
          </div>
          <Link
            to={user ? getHomePathForRole(user.role) : '/login'}
            className="text-xs font-semibold text-field hover:underline"
          >
            Explore full price intelligence →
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
            No verified mandi prices synced yet. Administrators can pull live daily rates from
            Agmarknet (data.gov.in) in one click.
          </div>
        ) : (
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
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
                  className="flex flex-col justify-between rounded-xl border border-line bg-paper/60 p-4 transition hover:border-field/40 hover:bg-card hover:shadow-xs"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="text-base font-bold text-ink">{obs.product_name}</h3>
                      <p className="mt-0.5 flex items-center gap-1 text-xs text-muted">
                        <MapPin className="h-3 w-3 shrink-0" aria-hidden="true" />
                        {obs.market_name}, {obs.district}
                      </p>
                    </div>
                    <span className="inline-flex items-center gap-1 rounded-full border border-emerald-300 bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-900">
                      <BadgeCheck className="h-3 w-3" aria-hidden="true" />
                      Verified
                    </span>
                  </div>

                  <div className="mt-3 flex items-baseline justify-between gap-2 border-t border-line/70 pt-3">
                    <div>
                      <p className="text-xl font-bold text-field-dark">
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
                          Range: ₹{minQtl}–₹{maxQtl} / qtl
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
            <p className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-clay">
              <Sprout className="h-3.5 w-3.5" aria-hidden="true" />
              Admin-Moderated Listings
            </p>
            <h2
              id="home-produce-heading"
              className="mt-1 text-xl font-bold tracking-tight text-ink"
            >
              Fresh Farm Produce
            </h2>
          </div>
          <Link
            to={user ? getHomePathForRole(user.role) : '/register'}
            className="text-xs font-semibold text-field hover:underline"
          >
            {user?.role === 'farmer' ? 'Manage your listings →' : 'Browse full catalog →'}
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
              <p className="text-sm font-semibold text-ink">
                No approved farmer harvests published yet
              </p>
              <p className="mt-1 text-xs text-muted">
                Sign in as a Farmer to publish produce using real Agmarknet mandi price references,
                then approve it from the Admin Moderation queue.
              </p>
            </div>
            <Link
              to={user ? getHomePathForRole(user.role) : '/login'}
              className="inline-flex items-center gap-1.5 rounded-lg bg-field px-4 py-2 text-xs font-semibold text-white hover:bg-field-dark"
            >
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              {user ? `Go to ${user.role} portal` : 'Sign in to publish'}
            </Link>
          </div>
        ) : (
          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {listings.map((item) => (
              <article
                key={item.id}
                className="flex flex-col justify-between rounded-xl border border-line bg-paper/50 p-4 transition hover:border-field/40 hover:bg-card hover:shadow-sm"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded-full bg-field/10 px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-field-dark">
                      {item.product_category}
                    </span>
                    {item.quality_grade ? (
                      <span className="text-[11px] font-medium text-muted">
                        Grade {item.quality_grade}
                      </span>
                    ) : null}
                  </div>
                  <h3 className="mt-2 text-base font-bold text-ink">{item.title}</h3>
                  <p className="mt-1 text-xs text-muted">
                    {item.product_name} · {item.farmer_display_name} · {item.location_label}
                  </p>
                </div>

                <div className="mt-4 flex items-end justify-between border-t border-line/70 pt-3">
                  <div>
                    <p className="text-lg font-bold text-field-dark">
                      {formatMoneyMinor(item.price_minor, item.currency)}
                      <span className="text-xs font-normal text-muted"> / {item.unit}</span>
                    </p>
                    <p className="text-[11px] text-muted">
                      {item.available_quantity} {item.unit} available
                    </p>
                  </div>
                  <Link
                    to={`/listings/${item.id}`}
                    className="inline-flex items-center gap-1 rounded-lg border border-field/30 bg-card px-3 py-1.5 text-xs font-semibold text-field-dark transition hover:bg-field hover:text-white"
                  >
                    View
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
