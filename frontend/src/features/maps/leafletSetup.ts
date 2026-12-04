import L from 'leaflet'
import 'leaflet/dist/leaflet.css'

export const OSM_TILE_URL = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
export const OSM_ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'

/** Default map center over India when no coordinates are selected yet. */
export const INDIA_DEFAULT_CENTER: [number, number] = [20.5937, 78.9629]
export const INDIA_DEFAULT_ZOOM = 5
export const PIN_FOCUSED_ZOOM = 13

export type PinVariant = 'selected' | 'pickup' | 'dropoff'

const PIN_COLORS: Record<PinVariant, { fill: string; ring: string; label: string }> = {
  selected: { fill: '#1b5e3b', ring: '#ffffff', label: 'P' },
  pickup: { fill: '#1b5e3b', ring: '#ffffff', label: 'F' },
  dropoff: { fill: '#8a4b32', ring: '#ffffff', label: 'D' },
}

/**
 * Create a self-contained inline SVG Leaflet DivIcon so marker icons never depend on
 * external PNG asset paths in Vite dev/prod builds.
 */
export function createMapPinIcon(variant: PinVariant): L.DivIcon {
  const { fill, ring, label } = PIN_COLORS[variant]
  const svg = `
    <svg xmlns="http://www.w3.org/2000/svg" width="30" height="40" viewBox="0 0 30 40" aria-hidden="true">
      <path d="M15 1C7.3 1 1 7.3 1 15c0 9.6 12.2 22.3 13.3 23.4a1 1 0 0 0 1.4 0C16.8 37.3 29 24.6 29 15 29 7.3 22.7 1 15 1z"
            fill="${fill}" stroke="${ring}" stroke-width="2" />
      <circle cx="15" cy="14.5" r="7.5" fill="${ring}" />
      <text x="15" y="18.5" text-anchor="middle" font-size="11" font-weight="700"
            font-family="system-ui, sans-serif" fill="${fill}">${label}</text>
    </svg>
  `.trim()

  return L.divIcon({
    html: svg,
    className: 'kisan-map-pin',
    iconSize: [30, 40],
    iconAnchor: [15, 39],
    popupAnchor: [0, -36],
  })
}

export function parseCoordinatePair(
  latitude: string,
  longitude: string,
): [number, number] | null {
  if (!latitude.trim() || !longitude.trim()) {
    return null
  }
  const lat = Number(latitude)
  const lng = Number(longitude)
  if (!Number.isFinite(lat) || !Number.isFinite(lng)) {
    return null
  }
  if (lat < -90 || lat > 90 || lng < -180 || lng > 180) {
    return null
  }
  return [lat, lng]
}
