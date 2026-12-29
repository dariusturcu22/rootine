import type { DrawEvents, Polygon as LeafletPolygon } from 'leaflet'
import { useCallback, useEffect, useRef, useState } from 'react'
import type { Parcel, ParcelGeometry } from '../../../lib/apiClient'
import { heatmapKeys, useParcelQueryClient, useUpdateParcel } from '../api/hooks'
import { PARCEL_PATH_OPTIONS } from '../utils/mapStyles'
import { getParcelEditError, restoreParcelLayer, type ParcelLayer } from '../utils/parcelEditing'
import { extractClosedRing } from '../utils/polygonGeometry'

export function useParcelEditing(parcels: Parcel[], onInteractionStart: () => void) {
  const queryClient = useParcelQueryClient()
  const [drawError, setDrawError] = useState<string | null>(null)
  const [editControlVersion, setEditControlVersion] = useState(0)
  const [interactionActive, setInteractionActive] = useState(false)
  const parcelsRef = useRef(parcels)
  const parcelLayersRef = useRef(new Map<string, ParcelLayer>())
  const hasInitializedParcelsRef = useRef(false)

  const refreshEditControl = useCallback(() => setEditControlVersion((version) => version + 1), [])

  useEffect(() => {
    parcelsRef.current = parcels
    if (parcels.length > 0 && !hasInitializedParcelsRef.current) {
      hasInitializedParcelsRef.current = true
      refreshEditControl()
    }
  }, [parcels, refreshEditControl])

  const refreshParcels = async () => {
    await queryClient.invalidateQueries({ queryKey: ['parcels'] })
    await queryClient.invalidateQueries({ queryKey: heatmapKeys.all })
    refreshEditControl()
  }
  const updateMutation = useUpdateParcel(refreshParcels, async () => {
    setDrawError('Unable to update parcel. Please try again.')
    await refreshParcels()
  })
  const updateMutationRef = useRef(updateMutation)
  useEffect(() => {
    updateMutationRef.current = updateMutation
  }, [updateMutation])

  const registerParcelLayer = useCallback((id: string, layer: LeafletPolygon | null) => {
    if (!layer) {
      parcelLayersRef.current.delete(id)
      return
    }
    const parcelLayer = layer as ParcelLayer
    parcelLayer.parcelId = id
    parcelLayersRef.current.set(id, parcelLayer)
  }, [])

  const startInteraction = useCallback(() => {
    setInteractionActive(true)
    onInteractionStart()
    setDrawError(null)
  }, [onInteractionStart])
  const endInteraction = useCallback(() => setInteractionActive(false), [])

  const handleParcelsEdited = useCallback(
    (event: DrawEvents.Edited) => {
      const edits: { layer: ParcelLayer; parcel: Parcel; geometry: ParcelGeometry }[] = []
      event.layers.eachLayer((layer) => {
        const parcelLayer = layer as ParcelLayer
        const parcel = parcelsRef.current.find(
          ({ id }) =>
            id === parcelLayer.parcelId || parcelLayersRef.current.get(id) === parcelLayer,
        )
        if (!parcel) return

        edits.push({
          layer: parcelLayer,
          parcel,
          geometry: { type: 'Polygon', coordinates: [extractClosedRing(parcelLayer)] },
        })
      })

      const updatedParcels = parcelsRef.current.map((parcel) => {
        const edit = edits.find((item) => item.parcel.id === parcel.id)
        return edit ? { ...parcel, geometry: edit.geometry } : parcel
      })
      const error = edits
        .map(({ geometry, parcel }) =>
          getParcelEditError(geometry.coordinates[0], parcel, updatedParcels),
        )
        .find((message) => message !== null)
      if (error) {
        edits.forEach(({ layer, parcel }) => restoreParcelLayer(layer, parcel))
        setDrawError(error)
        return
      }

      setDrawError(null)
      edits.forEach(({ layer, parcel, geometry }) => {
        queryClient.setQueryData<Parcel[]>(['parcels'], (currentParcels = []) =>
          currentParcels.map((currentParcel) =>
            currentParcel.id === parcel.id ? { ...currentParcel, geometry } : currentParcel,
          ),
        )
        layer.setStyle(PARCEL_PATH_OPTIONS)
        updateMutationRef.current.mutate({
          id: parcel.id,
          parcel: { name: parcel.name, crop: parcel.crop, geometry },
        })
      })
    },
    [queryClient],
  )

  const handleParcelEditStop = useCallback(() => {
    window.setTimeout(refreshEditControl, 0)
  }, [refreshEditControl])

  return {
    drawError,
    setDrawError,
    editControlVersion,
    interactionActive,
    refreshEditControl,
    registerParcelLayer,
    startInteraction,
    endInteraction,
    handleParcelsEdited,
    handleParcelEditStop,
  }
}
