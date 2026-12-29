import type { Polygon as LeafletPolygon } from 'leaflet'
import type { Parcel, Position } from '../../../lib/apiClient'
import { isValidPolygonRing, polygonsOverlap } from './polygonGeometry'

export type ParcelLayer = LeafletPolygon & { parcelId?: string }

export function getParcelEditError(
  ring: Position[],
  parcel: Parcel,
  parcels: Parcel[],
): string | null {
  if (!isValidPolygonRing(ring)) {
    return 'The parcel geometry must be a valid polygon.'
  }
  if (
    parcels.some(
      (otherParcel) =>
        otherParcel.id !== parcel.id && polygonsOverlap(ring, otherParcel.geometry.coordinates[0]),
    )
  ) {
    return 'This parcel overlaps an existing parcel. Edit it in a different area.'
  }
  return null
}

export function restoreParcelLayer(layer: ParcelLayer, parcel: Parcel): void {
  layer.setLatLngs(
    parcel.geometry.coordinates[0].map(([longitude, latitude]) => [latitude, longitude]),
  )
}
