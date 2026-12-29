import { bounds, latLngBounds, type LatLngTuple } from 'leaflet'
import { useMemo } from 'react'
import { CircleMarker, useMap } from 'react-leaflet'
import type { Parcel, RiskLevel } from '../../../lib/apiClient'
import { RISK_LEVEL_COLORS } from '../utils/mapStyles'

const MIN_VISIBLE_PARCEL_SIZE = 12
const PARCEL_MARKER_RADIUS = 10
const SELECTED_MARKER_RADIUS = 14
const PARCEL_MARKER_BORDER_WIDTH = 3

export function ParcelMarker({
  parcel,
  zoom,
  riskEnabled,
  riskLevel,
  selected,
  onSelectParcel,
}: {
  parcel: Parcel
  zoom: number
  riskEnabled: boolean
  riskLevel: RiskLevel | undefined
  selected: boolean
  onSelectParcel: (id: string) => void
}) {
  const map = useMap()
  const { center, visibleSize } = useMemo(() => {
    const ring = parcel.geometry.coordinates[0]
    const latLngs = ring.map(([longitude, latitude]): LatLngTuple => [latitude, longitude])
    const parcelCenter = latLngBounds(latLngs).getCenter()
    const pixelSize = bounds(latLngs.map((position) => map.project(position, zoom))).getSize()

    return {
      center: [parcelCenter.lat, parcelCenter.lng] as LatLngTuple,
      visibleSize: Math.max(pixelSize.x, pixelSize.y),
    }
  }, [map, parcel.geometry.coordinates, zoom])

  if (visibleSize >= MIN_VISIBLE_PARCEL_SIZE) return null

  const color = riskEnabled
    ? riskLevel
      ? RISK_LEVEL_COLORS[riskLevel]
      : 'var(--color-muted)'
    : 'var(--color-green)'

  return (
    <CircleMarker
      center={center}
      radius={selected ? SELECTED_MARKER_RADIUS : PARCEL_MARKER_RADIUS}
      pathOptions={{
        color: 'var(--color-surface)',
        fillColor: color,
        fillOpacity: 1,
        weight: PARCEL_MARKER_BORDER_WIDTH,
      }}
      eventHandlers={{ click: () => onSelectParcel(parcel.id) }}
    />
  )
}
