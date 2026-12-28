import type { DrawEvents, Layer, Polygon as LeafletPolygon } from 'leaflet'
import { useCallback, useEffect, useRef, useState, type Dispatch, type SetStateAction } from 'react'
import type { Parcel, ParcelGeometry } from '../../../lib/apiClient'
import { heatmapKeys, useCreateParcel, useParcelQueryClient } from '../api/hooks'
import { extractClosedRing, isValidPolygonRing, polygonsOverlap } from '../utils/polygonGeometry'

export function useParcelDrawing(
  parcels: Parcel[],
  setDrawError: Dispatch<SetStateAction<string | null>>,
  refreshEditControl: () => void,
) {
  const queryClient = useParcelQueryClient()
  const [geometry, setGeometry] = useState<ParcelGeometry | null>(null)
  const temporaryLayer = useRef<Layer | null>(null)
  const parcelsRef = useRef(parcels)

  useEffect(() => {
    parcelsRef.current = parcels
  }, [parcels])

  const createParcelMutation = useCreateParcel(async () => {
    temporaryLayer.current?.remove()
    temporaryLayer.current = null
    setGeometry(null)
    setDrawError(null)
    await queryClient.invalidateQueries({ queryKey: ['parcels'] })
    await queryClient.invalidateQueries({ queryKey: heatmapKeys.all })
    refreshEditControl()
  })

  const handlePolygonCreated = useCallback(
    (event: DrawEvents.Created) => {
      temporaryLayer.current = event.layer
      setDrawError(null)
      const coordinates = extractClosedRing(event.layer as LeafletPolygon)
      if (coordinates.length < 4) return

      let error: string | null = null
      if (!isValidPolygonRing(coordinates)) {
        error = 'The parcel geometry must be a valid polygon.'
      } else if (
        parcelsRef.current.some((parcel) =>
          polygonsOverlap(coordinates, parcel.geometry.coordinates[0] ?? []),
        )
      ) {
        error = 'This parcel overlaps an existing parcel. Draw a different area.'
      }

      if (error) {
        temporaryLayer.current?.remove()
        temporaryLayer.current = null
        setGeometry(null)
        setDrawError(error)
        return
      }
      setGeometry({ type: 'Polygon', coordinates: [coordinates] })
    },
    [setDrawError],
  )

  return { geometry, createParcelMutation, handlePolygonCreated }
}
