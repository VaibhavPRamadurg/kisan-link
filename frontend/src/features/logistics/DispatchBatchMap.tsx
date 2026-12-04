import L from 'leaflet'
import { useEffect, useRef, useState } from 'react'

import { ApiError } from '../../api/client'
import {
  createMapPinIcon,
  INDIA_DEFAULT_CENTER,
  INDIA_DEFAULT_ZOOM,
  OSM_ATTRIBUTION,
  OSM_TILE_URL,
  PIN_FOCUSED_ZOOM,
} from '../maps/leafletSetup'
import { fetchAdminBatchDispatchMap } from './api'
import type { BatchDispatchMap, BatchMapStop } from './types'

function buildPopupElement(stop: BatchMapStop): HTMLElement {
  const wrapper = document.createElement('div')
  wrapper.className = 'text-xs'

  const title = document.createElement('p')
  title.className = 'font-semibold'
  title.textContent = stop.label
  wrapper.appendChild(title)

  const area = document.createElement('p')
  area.textContent = stop.area_summary
  wrapper.appendChild(area)

  if (stop.estimated_weight_kg) {
    const wt = document.createElement('p')
    wt.textContent = `Est. weight: ${stop.estimated_weight_kg} kg`
    wrapper.appendChild(wt)
  }

  return wrapper
}

export function DispatchBatchMap({ batchId }: { batchId: string }) {
  const containerRef = useRef<HTMLDivElement | null>(null)
  const mapRef = useRef<L.Map | null>(null)

  const [data, setData] = useState<BatchDispatchMap | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    void fetchAdminBatchDispatchMap(batchId)
      .then((res) => {
        if (active) {
          setData(res)
          setError(null)
        }
      })
      .catch((err: unknown) => {
        if (active) {
          setError(err instanceof ApiError ? err.message : 'Unable to load batch dispatch map.')
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [batchId])

  useEffect(() => {
    const container = containerRef.current
    if (!container || !data) {
      return
    }

    const map = L.map(container, {
      center: INDIA_DEFAULT_CENTER,
      zoom: INDIA_DEFAULT_ZOOM,
      scrollWheelZoom: false,
    })

    L.tileLayer(OSM_TILE_URL, {
      attribution: OSM_ATTRIBUTION,
      maxZoom: 19,
    }).addTo(map)

    const allStops: BatchMapStop[] = [...data.pickup_stops, ...data.dropoff_stops]
    const coords: [number, number][] = []

    for (const stop of allStops) {
      if (stop.has_coordinates && stop.latitude !== null && stop.longitude !== null) {
        const point: [number, number] = [stop.latitude, stop.longitude]
        coords.push(point)
        const marker = L.marker(point, {
          icon: createMapPinIcon(stop.stop_type),
        }).addTo(map)
        marker.bindPopup(buildPopupElement(stop))
      }
    }

    if (coords.length === 1) {
      map.setView(coords[0], PIN_FOCUSED_ZOOM)
    } else if (coords.length > 1) {
      map.fitBounds(L.latLngBounds(coords), { padding: [32, 32], maxZoom: 14 })
    }

    mapRef.current = map
    return () => {
      map.remove()
      mapRef.current = null
    }
  }, [data])

  if (loading) {
    return (
      <div className="mt-3 rounded-md border border-line bg-card p-3 text-xs text-muted">
        Loading shared-delivery dispatch map…
      </div>
    )
  }

  if (error || !data) {
    return (
      <div role="alert" className="mt-3 rounded-md border border-red-300 bg-red-50 p-3 text-xs text-red-900">
        {error ?? 'Unable to load dispatch map.'}
      </div>
    )
  }

  return (
    <div className="mt-3 rounded-md border border-line bg-card p-3">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <p className="font-semibold text-ink">
          Dispatch Map · {data.batch_code} ({data.mapped_stops_count} pinned,{' '}
          {data.unmapped_stops_count} missing coordinates)
        </p>
        <div className="flex flex-wrap items-center gap-3 text-xs">
          <span className="inline-flex items-center gap-1.5 font-medium text-field-dark">
            <span className="inline-block h-2.5 w-2.5 rounded-full bg-field" aria-hidden="true" />
            F = Farmer pickup ({data.pickup_stops.length})
          </span>
          <span className="inline-flex items-center gap-1.5 font-medium text-clay">
            <span className="inline-block h-2.5 w-2.5 rounded-full bg-clay" aria-hidden="true" />
            D = Consumer dropoff ({data.dropoff_stops.length})
          </span>
        </div>
      </div>

      <p className="mt-1.5 rounded border border-amber-300 bg-amber-50/70 px-2.5 py-1.5 text-xs text-amber-950">
        {data.coordinate_source_note}
      </p>

      <div
        ref={containerRef}
        role="region"
        aria-label={`OpenStreetMap dispatch view for batch ${data.batch_code}`}
        className="mt-3 h-72 w-full overflow-hidden rounded-md border border-line bg-paper"
      />

      <div className="mt-3 grid gap-3 text-xs sm:grid-cols-2">
        <div>
          <p className="font-semibold text-ink">Farmer pickups ({data.pickup_stops.length})</p>
          {data.pickup_stops.length === 0 ? (
            <p className="mt-1 text-muted">No orders assigned to this batch yet.</p>
          ) : (
            <ul className="mt-1 flex flex-col gap-1">
              {data.pickup_stops.map((stop) => (
                <li key={stop.stop_id} className="rounded border border-line bg-paper px-2.5 py-1.5">
                  <p className="font-medium text-ink">{stop.label}</p>
                  <p className="text-muted">{stop.area_summary}</p>
                  <p className="text-muted">
                    {stop.has_coordinates && stop.latitude !== null && stop.longitude !== null
                      ? `Coords: ${stop.latitude.toFixed(5)}, ${stop.longitude.toFixed(5)}`
                      : 'Coordinates missing — farmer has not pinned pickup location yet'}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div>
          <p className="font-semibold text-ink">Consumer dropoffs ({data.dropoff_stops.length})</p>
          {data.dropoff_stops.length === 0 ? (
            <p className="mt-1 text-muted">No orders assigned to this batch yet.</p>
          ) : (
            <ul className="mt-1 flex flex-col gap-1">
              {data.dropoff_stops.map((stop) => (
                <li key={stop.stop_id} className="rounded border border-line bg-paper px-2.5 py-1.5">
                  <p className="font-medium text-ink">{stop.label}</p>
                  <p className="text-muted">
                    {stop.area_summary}
                    {stop.estimated_weight_kg ? ` · ${stop.estimated_weight_kg} kg` : ''}
                  </p>
                  <p className="text-muted">
                    {stop.has_coordinates && stop.latitude !== null && stop.longitude !== null
                      ? `Coords: ${stop.latitude.toFixed(5)}, ${stop.longitude.toFixed(5)}`
                      : 'Coordinates missing — order address has no pinned coordinates'}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  )
}
