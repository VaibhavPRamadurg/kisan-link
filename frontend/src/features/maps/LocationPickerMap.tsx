import L from 'leaflet'
import { useEffect, useRef, useState } from 'react'

import {
  createMapPinIcon,
  INDIA_DEFAULT_CENTER,
  INDIA_DEFAULT_ZOOM,
  OSM_ATTRIBUTION,
  OSM_TILE_URL,
  parseCoordinatePair,
  PIN_FOCUSED_ZOOM,
} from './leafletSetup'

interface LocationPickerMapProps {
  latitude: string
  longitude: string
  onSelect: (latitude: string, longitude: string) => void
  onClear: () => void
}

export function LocationPickerMap({
  latitude,
  longitude,
  onSelect,
  onClear,
}: LocationPickerMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null)
  const mapRef = useRef<L.Map | null>(null)
  const markerRef = useRef<L.Marker | null>(null)
  const onSelectRef = useRef(onSelect)

  const [locating, setLocating] = useState(false)
  const [geoMessage, setGeoMessage] = useState<string | null>(null)

  useEffect(() => {
    onSelectRef.current = onSelect
  }, [onSelect])

  useEffect(() => {
    const container = containerRef.current
    if (!container || mapRef.current) {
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

    map.on('click', (event: L.LeafletMouseEvent) => {
      const nextLat = event.latlng.lat.toFixed(6)
      const nextLng = event.latlng.lng.toFixed(6)
      setGeoMessage(`Pin placed at ${nextLat}, ${nextLng}.`)
      onSelectRef.current(nextLat, nextLng)
    })

    mapRef.current = map

    return () => {
      markerRef.current?.remove()
      markerRef.current = null
      map.remove()
      mapRef.current = null
    }
  }, [])

  useEffect(() => {
    const map = mapRef.current
    if (!map) {
      return
    }

    const parsed = parseCoordinatePair(latitude, longitude)
    if (!parsed) {
      if (markerRef.current) {
        markerRef.current.remove()
        markerRef.current = null
      }
      return
    }

    const [lat, lng] = parsed
    if (!markerRef.current) {
      const marker = L.marker([lat, lng], {
        draggable: true,
        icon: createMapPinIcon('selected'),
      }).addTo(map)

      marker.on('dragend', () => {
        const pos = marker.getLatLng()
        const nextLat = pos.lat.toFixed(6)
        const nextLng = pos.lng.toFixed(6)
        setGeoMessage(`Pin moved to ${nextLat}, ${nextLng}.`)
        onSelectRef.current(nextLat, nextLng)
      })
      markerRef.current = marker
    } else {
      markerRef.current.setLatLng([lat, lng])
    }

    const targetZoom = Math.max(map.getZoom(), PIN_FOCUSED_ZOOM)
    map.setView([lat, lng], targetZoom)
  }, [latitude, longitude])

  function handleUseCurrentLocation() {
    setGeoMessage(null)
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      setGeoMessage('Browser geolocation is unavailable. Click on the map or enter coordinates manually.')
      return
    }

    setLocating(true)
    navigator.geolocation.getCurrentPosition(
      (position) => {
        const nextLat = position.coords.latitude.toFixed(6)
        const nextLng = position.coords.longitude.toFixed(6)
        onSelect(nextLat, nextLng)
        setGeoMessage(`Detected location: ${nextLat}, ${nextLng}. Drag the pin to adjust if needed.`)
        setLocating(false)
      },
      () => {
        setGeoMessage(
          'Could not read your location (permission denied or unavailable). Click on the map or type coordinates.',
        )
        setLocating(false)
      },
      { enableHighAccuracy: true, timeout: 8000 },
    )
  }

  const hasCoords = parseCoordinatePair(latitude, longitude) !== null

  return (
    <div className="rounded-md border border-line bg-paper p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-sm font-medium text-ink">Pin location on OpenStreetMap (optional)</p>
          <p className="text-xs text-muted">
            Click anywhere on the map or drag the pin to set coordinates, or type latitude/longitude
            below.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={handleUseCurrentLocation}
            disabled={locating}
            className="rounded-md border border-line bg-card px-2.5 py-1 text-xs font-medium text-ink hover:bg-line/30 disabled:opacity-60"
          >
            {locating ? 'Locating…' : 'Use my current location'}
          </button>
          {hasCoords ? (
            <button
              type="button"
              onClick={() => {
                setGeoMessage('Pin cleared.')
                onClear()
              }}
              className="rounded-md border border-clay/40 bg-card px-2.5 py-1 text-xs font-medium text-clay hover:bg-clay/10"
            >
              Clear pin
            </button>
          ) : null}
        </div>
      </div>

      <div
        ref={containerRef}
        role="region"
        aria-label="Interactive OpenStreetMap location picker"
        className="mt-3 h-64 w-full overflow-hidden rounded-md border border-line bg-card"
      />

      <div aria-live="polite" className="mt-2 text-xs text-muted">
        {geoMessage ? <p className="font-medium text-field-dark">{geoMessage}</p> : null}
        <p className="mt-1">
          Privacy note: exact farm pickup coordinates are used only for admin shared-delivery
          coordination and are never shown publicly on produce listings.
        </p>
      </div>
    </div>
  )
}
