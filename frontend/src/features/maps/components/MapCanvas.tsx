import type { DrawEvents } from 'leaflet'
import { FeatureGroup, MapContainer, TileLayer } from 'react-leaflet'
import { EditControl } from 'react-leaflet-draw'
import {
  MAP_CENTER,
  MAP_IMAGERY_URL,
  MAP_LABELS_URL,
  MAP_TILE_MAX_ZOOM,
  MAP_ZOOM,
} from '../../../config/env'
import type { Parcel, RiskLevel } from '../../../lib/apiClient'
import type { useParcelEditing } from '../hooks/useParcelEditing'
import { MapDrawEventsListener } from './MapDrawEventsListener'
import { ParcelMarker } from './ParcelMarker'
import { ParcelPolygon } from './ParcelPolygon'

const PARCEL_LABEL_ZOOM = 9

export function MapCanvas({
  parcels,
  riskLevels,
  riskEnabled,
  selectedParcelId,
  mapZoom,
  onZoomChange,
  onSelectParcel,
  onPolygonCreated,
  editor,
}: {
  parcels: Parcel[]
  riskLevels: (RiskLevel | undefined)[]
  riskEnabled: boolean
  selectedParcelId: string | null
  mapZoom: number
  onZoomChange: (zoom: number) => void
  onSelectParcel: (id: string) => void
  onPolygonCreated: (event: DrawEvents.Created) => void
  editor: ReturnType<typeof useParcelEditing>
}) {
  return (
    <MapContainer center={MAP_CENTER} zoom={MAP_ZOOM} className="rootine-leaflet-map">
      <MapDrawEventsListener
        onZoomChange={onZoomChange}
        onEditStart={editor.startInteraction}
        onEdited={editor.handleParcelsEdited}
        onEditStop={editor.handleParcelEditStop}
        onDrawStart={editor.startInteraction}
        onInteractionEnd={editor.endInteraction}
      />
      <TileLayer
        attribution="Tiles &copy; Esri"
        url={MAP_IMAGERY_URL}
        maxZoom={MAP_TILE_MAX_ZOOM}
      />
      <TileLayer url={MAP_LABELS_URL} maxZoom={MAP_TILE_MAX_ZOOM} />
      {!editor.interactionActive &&
        parcels.map((parcel, index) => (
          <ParcelMarker
            key={parcel.id}
            parcel={parcel}
            zoom={mapZoom}
            riskEnabled={riskEnabled}
            riskLevel={riskLevels[index]}
            selected={parcel.id === selectedParcelId}
            onSelectParcel={onSelectParcel}
          />
        ))}
      <FeatureGroup key={editor.editControlVersion}>
        {parcels.map((parcel, index) => (
          <ParcelPolygon
            key={parcel.id}
            parcel={parcel}
            showLabel={mapZoom >= PARCEL_LABEL_ZOOM}
            riskEnabled={riskEnabled}
            riskLevel={riskLevels[index]}
            onRegisterLayer={editor.registerParcelLayer}
            onSelectParcel={onSelectParcel}
          />
        ))}
        <EditControl
          position="topright"
          onCreated={onPolygonCreated}
          edit={{ remove: false }}
          draw={{
            polygon: true,
            rectangle: false,
            circle: false,
            marker: false,
            polyline: false,
            circlemarker: false,
          }}
        />
      </FeatureGroup>
    </MapContainer>
  )
}
