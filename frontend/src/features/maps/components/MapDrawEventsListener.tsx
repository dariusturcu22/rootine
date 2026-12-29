import { useEffect } from 'react'
import type { DrawEvents, LeafletEvent } from 'leaflet'
import { useMapEvents } from 'react-leaflet'

export function MapDrawEventsListener({
  onZoomChange,
  onEditStart,
  onEdited,
  onEditStop,
  onDrawStart,
  onInteractionEnd,
}: {
  onZoomChange: (zoom: number) => void
  onEditStart: () => void
  onEdited: (event: DrawEvents.Edited) => void
  onEditStop: () => void
  onDrawStart: () => void
  onInteractionEnd: () => void
}) {
  const map = useMapEvents({
    zoomend: (event) => onZoomChange(event.target.getZoom()),
  })

  useEffect(() => {
    if (typeof ResizeObserver === 'undefined') return

    const observer = new ResizeObserver(() => map.invalidateSize())
    observer.observe(map.getContainer())
    return () => observer.disconnect()
  }, [map])

  useEffect(() => {
    // The drawing control does not remove its wrapped edit callbacks when it unmounts.
    const handleEdited = (event: LeafletEvent) => onEdited(event as DrawEvents.Edited)
    const handleEditStop = () => {
      onInteractionEnd()
      onEditStop()
    }

    map.on('draw:editstart', onEditStart)
    map.on('draw:edited', handleEdited)
    map.on('draw:drawstart', onDrawStart)
    map.on('draw:drawstop', onInteractionEnd)
    map.on('draw:editstop', handleEditStop)

    return () => {
      map.off('draw:editstart', onEditStart)
      map.off('draw:edited', handleEdited)
      map.off('draw:drawstart', onDrawStart)
      map.off('draw:drawstop', onInteractionEnd)
      map.off('draw:editstop', handleEditStop)
    }
  }, [map, onEditStart, onEdited, onEditStop, onDrawStart, onInteractionEnd])

  return null
}
