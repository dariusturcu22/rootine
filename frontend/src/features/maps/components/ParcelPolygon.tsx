import type { Polygon as LeafletPolygon } from 'leaflet'
import { useMemo } from 'react'
import { Polygon, Tooltip } from 'react-leaflet'
import type { Parcel, RiskLevel } from '../../../lib/apiClient'
import { PARCEL_PATH_OPTIONS, RISK_LEVEL_COLORS } from '../utils/mapStyles'

export function ParcelPolygon({
  parcel,
  showLabel,
  riskLevel,
  riskEnabled,
  onRegisterLayer,
  onSelectParcel,
}: {
  parcel: Parcel
  showLabel: boolean
  riskLevel: RiskLevel | undefined
  riskEnabled: boolean
  onRegisterLayer: (id: string, layer: LeafletPolygon | null) => void
  onSelectParcel: (id: string) => void
}) {
  const positions = useMemo(
    () =>
      parcel.geometry.coordinates[0].map(([longitude, latitude]): [number, number] => [
        latitude,
        longitude,
      ]),
    [parcel.geometry.coordinates],
  )

  return (
    <Polygon
      ref={(layer) => onRegisterLayer(parcel.id, layer)}
      eventHandlers={{
        click: () => onSelectParcel(parcel.id),
      }}
      positions={positions}
      pathOptions={
        riskEnabled
          ? {
              color: riskLevel ? RISK_LEVEL_COLORS[riskLevel] : 'var(--color-muted)',
              fillColor: riskLevel ? RISK_LEVEL_COLORS[riskLevel] : 'var(--color-muted)',
              fillOpacity: 0.72,
            }
          : PARCEL_PATH_OPTIONS
      }
    >
      {showLabel && (
        <Tooltip permanent direction="center" className="parcel-name-label">
          {parcel.name}
        </Tooltip>
      )}
    </Polygon>
  )
}
