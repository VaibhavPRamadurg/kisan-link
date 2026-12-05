import { useEffect, useState } from 'react'

import { ApiError } from '../../api/client'
import { useLanguage } from '../i18n/useLanguage'
import { listOrders } from '../orders/api'
import type { OrderRecord } from '../orders/types'
import {
  assignOrderToBatch,
  createAdminDeliveryBatch,
  createAdminServiceArea,
  listAdminDeliveryBatches,
  listAdminServiceAreas,
  unassignOrderAssignment,
  updateDeliveryBatchStatus,
} from './api'
import { DispatchBatchMap } from './DispatchBatchMap'
import { BATCH_STATUS_BADGES, formatDeliveryWindow, HANDLING_LABELS } from './format'
import type { DeliveryBatch, HandlingRequirement, ServiceArea } from './types'

const HANDLING_MODES: HandlingRequirement[] = ['ambient', 'chilled', 'fragile']

function toLocalDateTimeValue(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}`
}

export function AdminLogisticsSection() {
  const { t } = useLanguage()
  const [areas, setAreas] = useState<ServiceArea[]>([])
  const [batches, setBatches] = useState<DeliveryBatch[]>([])
  const [orders, setOrders] = useState<OrderRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)
  const [openMapBatchId, setOpenMapBatchId] = useState<string | null>(null)

  // Service area form
  const [areaSlug, setAreaSlug] = useState('')
  const [areaName, setAreaName] = useState('')
  const [areaDistrict, setAreaDistrict] = useState('')
  const [areaState, setAreaState] = useState('')
  const [areaPrefixes, setAreaPrefixes] = useState('')
  const [busyArea, setBusyArea] = useState(false)

  // Batch form
  const [selectedAreaId, setSelectedAreaId] = useState('')
  const [batchCode, setBatchCode] = useState('')
  const [routeLabel, setRouteLabel] = useState('')
  const [windowStart, setWindowStart] = useState(() =>
    toLocalDateTimeValue(new Date(Date.now() + 2 * 3600 * 1000)),
  )
  const [windowEnd, setWindowEnd] = useState(() =>
    toLocalDateTimeValue(new Date(Date.now() + 6 * 3600 * 1000)),
  )
  const [maxWeightKg, setMaxWeightKg] = useState('100')
  const [maxOrders, setMaxOrders] = useState('10')
  const [handlingMode, setHandlingMode] = useState<HandlingRequirement>('ambient')
  const [busyBatch, setBusyBatch] = useState(false)

  // Assign order form per batch
  const [assignOrderIds, setAssignOrderIds] = useState<Record<string, string>>({})
  const [assignWeights, setAssignWeights] = useState<Record<string, string>>({})
  const [assignHandlings, setAssignHandlings] = useState<Record<string, HandlingRequirement>>({})
  const [busyBatchId, setBusyBatchId] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    void Promise.all([
      listAdminServiceAreas(),
      listAdminDeliveryBatches(),
      listOrders({ limit: 30 }),
    ])
      .then(([areaRes, batchRes, orderRes]) => {
        if (!active) return
        setAreas(areaRes.items)
        setBatches(batchRes.items)
        setOrders(orderRes.items)
        if (areaRes.items.length > 0) {
          setSelectedAreaId((prev) => prev || areaRes.items[0].id)
        }
        setError(null)
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof ApiError ? err.message : 'Unable to load logistics operations.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  async function handleCreateArea(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setError(null)
    setStatusMessage(null)
    setBusyArea(true)
    try {
      const created = await createAdminServiceArea({
        slug: areaSlug.trim().toLowerCase(),
        name: areaName.trim(),
        district: areaDistrict.trim(),
        state: areaState.trim(),
        postal_prefixes: areaPrefixes
          .split(',')
          .map((p) => p.trim())
          .filter(Boolean),
      })
      setAreas((prev) => [...prev, created])
      setSelectedAreaId(created.id)
      setAreaSlug('')
      setAreaName('')
      setAreaDistrict('')
      setAreaState('')
      setAreaPrefixes('')
      setStatusMessage(`Created service area "${created.name}" (${created.district}).`)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to create service area.')
    } finally {
      setBusyArea(false)
    }
  }

  async function handleCreateBatch(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setError(null)
    setStatusMessage(null)

    const startDate = new Date(windowStart)
    const endDate = new Date(windowEnd)
    if (Number.isNaN(startDate.getTime()) || Number.isNaN(endDate.getTime())) {
      setError('Enter valid batch window start and end timestamps.')
      return
    }
    const parsedMaxOrders = Number.parseInt(maxOrders, 10)
    if (!Number.isFinite(parsedMaxOrders) || parsedMaxOrders <= 0) {
      setError('Max orders must be a positive integer.')
      return
    }

    setBusyBatch(true)
    try {
      const created = await createAdminDeliveryBatch({
        service_area_id: selectedAreaId,
        batch_code: batchCode.trim(),
        route_label: routeLabel.trim(),
        window_start_at: startDate.toISOString(),
        window_end_at: endDate.toISOString(),
        max_weight_kg: maxWeightKg.trim(),
        max_orders: parsedMaxOrders,
        handling_mode: handlingMode,
      })
      setBatches((prev) => [created, ...prev])
      setBatchCode('')
      setRouteLabel('')
      setStatusMessage(`Created shared-delivery batch "${created.batch_code}".`)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to create delivery batch.')
    } finally {
      setBusyBatch(false)
    }
  }

  async function handleAssignOrder(batch: DeliveryBatch) {
    const orderId = assignOrderIds[batch.id] || orders[0]?.id || ''
    if (!orderId) {
      setError('Select an order to assign to this batch.')
      return
    }
    const weight = (assignWeights[batch.id] ?? '5').trim()
    const handling = assignHandlings[batch.id] ?? 'ambient'

    setBusyBatchId(batch.id)
    setError(null)
    setStatusMessage(null)
    try {
      const updated = await assignOrderToBatch(batch.id, {
        order_id: orderId,
        estimated_weight_kg: weight,
        handling_requirement: handling,
      })
      setBatches((prev) => prev.map((b) => (b.id === updated.id ? updated : b)))
      setStatusMessage(`Assigned order #${orderId.slice(0, 8)} to batch ${updated.batch_code}.`)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Order could not be assigned.')
    } finally {
      setBusyBatchId(null)
    }
  }

  async function handleBatchStatus(
    batch: DeliveryBatch,
    target: 'dispatched' | 'completed' | 'cancelled',
  ) {
    setBusyBatchId(batch.id)
    setError(null)
    setStatusMessage(null)
    try {
      const updated = await updateDeliveryBatchStatus(batch.id, target)
      setBatches((prev) => prev.map((b) => (b.id === updated.id ? updated : b)))
      setStatusMessage(`Batch ${updated.batch_code} updated to ${BATCH_STATUS_BADGES[updated.status].label}.`)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to update batch status.')
    } finally {
      setBusyBatchId(null)
    }
  }

  async function handleUnassign(batchId: string, assignmentId: string) {
    setBusyBatchId(batchId)
    setError(null)
    setStatusMessage(null)
    try {
      await unassignOrderAssignment(assignmentId, 'Unassigned by admin for rebalancing')
      const refreshed = await listAdminDeliveryBatches()
      setBatches(refreshed.items)
      setStatusMessage('Order unassigned and batch capacity restored (audited).')
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to unassign order.')
    } finally {
      setBusyBatchId(null)
    }
  }

  return (
    <section
      aria-labelledby="admin-logistics-heading"
      className="rounded-lg border border-line bg-card p-6"
    >
      <div>
        <h3 id="admin-logistics-heading" className="text-lg font-semibold text-ink">
          {t('admin.logisticsHeading')}
        </h3>
        <p className="mt-1 text-sm text-muted">
          Orders can join a shared-delivery batch only after passing all 6 transparent feasibility
          checks (order state, service area, window overlap, weight & order capacity, handling
          compatibility, and assignment lock).
        </p>
      </div>

      <div aria-live="polite" className="mt-3 text-sm">
        {error ? (
          <p className="rounded-md border border-red-300 bg-red-50 px-3 py-2 text-red-900">
            {error}
          </p>
        ) : null}
        {statusMessage ? (
          <p className="rounded-md border border-emerald-300 bg-emerald-50 px-3 py-2 text-emerald-900">
            {statusMessage}
          </p>
        ) : null}
      </div>

      {loading ? (
        <p className="mt-4 text-sm text-muted" role="status">
          Loading service areas and delivery batches…
        </p>
      ) : (
        <>
          <div className="mt-5 grid gap-6 lg:grid-cols-2">
            <form
              aria-labelledby="create-service-area-heading"
              onSubmit={handleCreateArea}
              className="flex flex-col gap-3 rounded-md border border-line bg-paper p-4"
            >
              <h4 id="create-service-area-heading" className="text-base font-semibold text-ink">
                1. Register service area
              </h4>
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="flex flex-col gap-1">
                  <label htmlFor="area-slug" className="text-xs font-medium">
                    Slug *
                  </label>
                  <input
                    id="area-slug"
                    type="text"
                    required
                    value={areaSlug}
                    onChange={(e) => setAreaSlug(e.target.value)}
                    placeholder="belagavi-core"
                    className="rounded-md border border-line bg-card px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div className="flex flex-col gap-1">
                  <label htmlFor="area-name" className="text-xs font-medium">
                    Area name *
                  </label>
                  <input
                    id="area-name"
                    type="text"
                    required
                    value={areaName}
                    onChange={(e) => setAreaName(e.target.value)}
                    placeholder="Belagavi Core"
                    className="rounded-md border border-line bg-card px-2.5 py-1.5 text-sm"
                  />
                </div>
              </div>
              <div className="grid gap-3 sm:grid-cols-3">
                <div className="flex flex-col gap-1">
                  <label htmlFor="area-district" className="text-xs font-medium">
                    District *
                  </label>
                  <input
                    id="area-district"
                    type="text"
                    required
                    value={areaDistrict}
                    onChange={(e) => setAreaDistrict(e.target.value)}
                    placeholder="Belagavi"
                    className="rounded-md border border-line bg-card px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div className="flex flex-col gap-1">
                  <label htmlFor="area-state" className="text-xs font-medium">
                    State *
                  </label>
                  <input
                    id="area-state"
                    type="text"
                    required
                    value={areaState}
                    onChange={(e) => setAreaState(e.target.value)}
                    placeholder="Karnataka"
                    className="rounded-md border border-line bg-card px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div className="flex flex-col gap-1">
                  <label htmlFor="area-prefixes" className="text-xs font-medium">
                    Postal prefixes
                  </label>
                  <input
                    id="area-prefixes"
                    type="text"
                    value={areaPrefixes}
                    onChange={(e) => setAreaPrefixes(e.target.value)}
                    placeholder="590"
                    className="rounded-md border border-line bg-card px-2.5 py-1.5 text-sm"
                  />
                </div>
              </div>
              <button
                type="submit"
                disabled={busyArea}
                className="self-start rounded-md bg-field px-4 py-2 text-xs font-semibold text-white disabled:opacity-60"
              >
                {busyArea ? 'Saving…' : 'Create service area'}
              </button>
            </form>

            <form
              aria-labelledby="create-batch-heading"
              onSubmit={handleCreateBatch}
              className="flex flex-col gap-3 rounded-md border border-line bg-paper p-4"
            >
              <h4 id="create-batch-heading" className="text-base font-semibold text-ink">
                2. Schedule shared-delivery batch
              </h4>
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="flex flex-col gap-1">
                  <label htmlFor="batch-area" className="text-xs font-medium">
                    Service area *
                  </label>
                  <select
                    id="batch-area"
                    required
                    value={selectedAreaId}
                    onChange={(e) => setSelectedAreaId(e.target.value)}
                    className="rounded-md border border-line bg-card px-2.5 py-1.5 text-sm"
                  >
                    {areas.length === 0 ? <option value="">Create an area first</option> : null}
                    {areas.map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.name} ({a.district}, {a.state})
                      </option>
                    ))}
                  </select>
                </div>
                <div className="flex flex-col gap-1">
                  <label htmlFor="batch-code" className="text-xs font-medium">
                    Batch code *
                  </label>
                  <input
                    id="batch-code"
                    type="text"
                    required
                    value={batchCode}
                    onChange={(e) => setBatchCode(e.target.value)}
                    placeholder="BLG-AM-01"
                    className="rounded-md border border-line bg-card px-2.5 py-1.5 text-sm"
                  />
                </div>
              </div>

              <div className="flex flex-col gap-1">
                <label htmlFor="batch-route" className="text-xs font-medium">
                  Route label *
                </label>
                <input
                  id="batch-route"
                  type="text"
                  required
                  value={routeLabel}
                  onChange={(e) => setRouteLabel(e.target.value)}
                  placeholder="Belagavi North Shared Van"
                  className="rounded-md border border-line bg-card px-2.5 py-1.5 text-sm"
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div className="flex flex-col gap-1">
                  <label htmlFor="batch-start" className="text-xs font-medium">
                    Window start *
                  </label>
                  <input
                    id="batch-start"
                    type="datetime-local"
                    required
                    value={windowStart}
                    onChange={(e) => setWindowStart(e.target.value)}
                    className="rounded-md border border-line bg-card px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div className="flex flex-col gap-1">
                  <label htmlFor="batch-end" className="text-xs font-medium">
                    Window end *
                  </label>
                  <input
                    id="batch-end"
                    type="datetime-local"
                    required
                    value={windowEnd}
                    onChange={(e) => setWindowEnd(e.target.value)}
                    className="rounded-md border border-line bg-card px-2.5 py-1.5 text-sm"
                  />
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-3">
                <div className="flex flex-col gap-1">
                  <label htmlFor="batch-weight" className="text-xs font-medium">
                    Max weight (kg) *
                  </label>
                  <input
                    id="batch-weight"
                    type="text"
                    inputMode="decimal"
                    required
                    value={maxWeightKg}
                    onChange={(e) => setMaxWeightKg(e.target.value)}
                    className="rounded-md border border-line bg-card px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div className="flex flex-col gap-1">
                  <label htmlFor="batch-orders" className="text-xs font-medium">
                    Max orders *
                  </label>
                  <input
                    id="batch-orders"
                    type="text"
                    inputMode="numeric"
                    required
                    value={maxOrders}
                    onChange={(e) => setMaxOrders(e.target.value)}
                    className="rounded-md border border-line bg-card px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div className="flex flex-col gap-1">
                  <label htmlFor="batch-handling" className="text-xs font-medium">
                    Handling *
                  </label>
                  <select
                    id="batch-handling"
                    value={handlingMode}
                    onChange={(e) => setHandlingMode(e.target.value as HandlingRequirement)}
                    className="rounded-md border border-line bg-card px-2.5 py-1.5 text-sm"
                  >
                    {HANDLING_MODES.map((m) => (
                      <option key={m} value={m}>
                        {HANDLING_LABELS[m]}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <button
                type="submit"
                disabled={busyBatch || areas.length === 0}
                className="self-start rounded-md bg-field px-4 py-2 text-xs font-semibold text-white disabled:opacity-60"
              >
                {busyBatch ? 'Scheduling…' : 'Create delivery batch'}
              </button>
            </form>
          </div>

          <div className="mt-6 flex flex-col gap-3">
            <h4 className="text-base font-semibold text-ink">Delivery batches ({batches.length})</h4>
            {batches.length === 0 ? (
              <p className="rounded-md border border-dashed border-line bg-paper p-4 text-sm text-muted">
                No shared-delivery batches scheduled yet.
              </p>
            ) : (
              batches.map((batch) => {
                const badge = BATCH_STATUS_BADGES[batch.status]
                const canAssign = batch.status === 'planned' || batch.status === 'assigned'
                return (
                  <article
                    key={batch.id}
                    className="rounded-md border border-line bg-paper p-4 text-sm"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <p className="font-semibold text-ink">
                          {batch.batch_code} · {batch.route_label}
                        </p>
                        <p className="text-xs text-muted">
                          Area: {batch.service_area_name} ({batch.service_area_district},{' '}
                          {batch.service_area_state}) ·{' '}
                          {formatDeliveryWindow(batch.window_start_at, batch.window_end_at)}
                        </p>
                        <p className="mt-0.5 text-xs text-muted">
                          Capacity: {batch.reserved_weight_kg}/{batch.max_weight_kg} kg ·{' '}
                          {batch.assigned_orders_count}/{batch.max_orders} orders · Handling:{' '}
                          {HANDLING_LABELS[batch.handling_mode]}
                        </p>
                      </div>
                      <span
                        className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${badge.tone}`}
                      >
                        {badge.label}
                      </span>
                    </div>

                    {batch.assignments.length > 0 ? (
                      <ul className="mt-3 flex flex-col gap-1.5 text-xs">
                        {batch.assignments.map((a) => (
                          <li
                            key={a.id}
                            className="flex flex-wrap items-center justify-between gap-2 rounded border border-line bg-card px-2.5 py-1.5"
                          >
                            <span>
                              Order #{a.order_id.slice(0, 8)} · {a.estimated_weight_kg} kg ·{' '}
                              {HANDLING_LABELS[a.handling_requirement]} ({a.status})
                            </span>
                            {a.status === 'assigned' ? (
                              <button
                                type="button"
                                disabled={busyBatchId === batch.id}
                                onClick={() => handleUnassign(batch.id, a.id)}
                                className="font-medium text-red-700 hover:underline"
                              >
                                Unassign
                              </button>
                            ) : null}
                          </li>
                        ))}
                      </ul>
                    ) : null}

                    {canAssign && orders.length > 0 ? (
                      <div className="mt-3 flex flex-wrap items-end gap-2 rounded border border-line bg-card p-2.5 text-xs">
                        <div className="flex flex-col gap-1">
                          <label htmlFor={`assign-order-${batch.id}`} className="font-medium">
                            Order
                          </label>
                          <select
                            id={`assign-order-${batch.id}`}
                            value={assignOrderIds[batch.id] ?? orders[0]?.id ?? ''}
                            onChange={(e) =>
                              setAssignOrderIds((prev) => ({
                                ...prev,
                                [batch.id]: e.target.value,
                              }))
                            }
                            className="rounded border border-line bg-paper px-2 py-1"
                          >
                            {orders.map((o) => (
                              <option key={o.id} value={o.id}>
                                #{o.id.slice(0, 8)} ({o.status} ·{' '}
                                {o.delivery_address_snapshot.district ?? '—'})
                              </option>
                            ))}
                          </select>
                        </div>
                        <div className="flex flex-col gap-1">
                          <label htmlFor={`assign-wt-${batch.id}`} className="font-medium">
                            Est. kg
                          </label>
                          <input
                            id={`assign-wt-${batch.id}`}
                            type="text"
                            inputMode="decimal"
                            value={assignWeights[batch.id] ?? '5'}
                            onChange={(e) =>
                              setAssignWeights((prev) => ({
                                ...prev,
                                [batch.id]: e.target.value,
                              }))
                            }
                            className="w-20 rounded border border-line bg-paper px-2 py-1"
                          />
                        </div>
                        <div className="flex flex-col gap-1">
                          <label htmlFor={`assign-h-${batch.id}`} className="font-medium">
                            Handling
                          </label>
                          <select
                            id={`assign-h-${batch.id}`}
                            value={assignHandlings[batch.id] ?? 'ambient'}
                            onChange={(e) =>
                              setAssignHandlings((prev) => ({
                                ...prev,
                                [batch.id]: e.target.value as HandlingRequirement,
                              }))
                            }
                            className="rounded border border-line bg-paper px-2 py-1"
                          >
                            {HANDLING_MODES.map((m) => (
                              <option key={m} value={m}>
                                {m}
                              </option>
                            ))}
                          </select>
                        </div>
                        <button
                          type="button"
                          disabled={busyBatchId === batch.id}
                          onClick={() => handleAssignOrder(batch)}
                          className="rounded bg-field px-3 py-1.5 font-semibold text-white disabled:opacity-60"
                        >
                          Assign order
                        </button>
                      </div>
                    ) : null}

                    <div className="mt-3 flex flex-wrap gap-2">
                      <button
                        type="button"
                        aria-expanded={openMapBatchId === batch.id}
                        onClick={() =>
                          setOpenMapBatchId((prev) => (prev === batch.id ? null : batch.id))
                        }
                        className="rounded border border-line bg-card px-3 py-1.5 text-xs font-medium text-ink hover:bg-line/30"
                      >
                        {openMapBatchId === batch.id ? t('admin.hideMap') : t('admin.viewMap')}
                      </button>
                      {batch.status === 'assigned' ? (
                        <button
                          type="button"
                          disabled={busyBatchId === batch.id}
                          onClick={() => handleBatchStatus(batch, 'dispatched')}
                          className="rounded bg-field px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-60"
                        >
                          Dispatch batch
                        </button>
                      ) : null}
                      {batch.status === 'dispatched' ? (
                        <button
                          type="button"
                          disabled={busyBatchId === batch.id}
                          onClick={() => handleBatchStatus(batch, 'completed')}
                          className="rounded bg-field px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-60"
                        >
                          Mark batch completed
                        </button>
                      ) : null}
                      {batch.status !== 'completed' && batch.status !== 'cancelled' ? (
                        <button
                          type="button"
                          disabled={busyBatchId === batch.id}
                          onClick={() => handleBatchStatus(batch, 'cancelled')}
                          className="rounded border border-red-300 bg-red-50 px-3 py-1.5 text-xs font-semibold text-red-900 disabled:opacity-60"
                        >
                          Cancel batch
                        </button>
                      ) : null}
                    </div>

                    {openMapBatchId === batch.id ? (
                      <DispatchBatchMap
                        key={`${batch.id}-${batch.assigned_orders_count}`}
                        batchId={batch.id}
                      />
                    ) : null}
                  </article>
                )
              })
            )}
          </div>
        </>
      )}
    </section>
  )
}
