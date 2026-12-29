import 'leaflet/dist/leaflet.css'
import 'leaflet-draw/dist/leaflet.draw.css'
import { useState, useCallback } from 'react'
import { Toggle } from '../../../components'
import { MAP_ZOOM } from '../../../config/env'
import type { Parcel } from '../../../lib/apiClient'
import {
  useCrops,
  useDeleteParcel,
  heatmapKeys,
  useParcelQueryClient,
  useParcels,
} from '../api/hooks'
import { useParcelRisks } from '../../weather/api/hooks'
import { RiskLegend } from '../../weather/components/RiskDetails'
import { useParcelDrawing } from '../hooks/useParcelDrawing'
import { useParcelEditing } from '../hooks/useParcelEditing'
import { MapCanvas } from './MapCanvas'
import { MapNotices } from './MapNotices'
import { ParcelDetailsPanel } from './ParcelDetailsPanel'
import { ParcelForm } from './ParcelForm'
import './MapView.css'

export function MapView() {
  const queryClient = useParcelQueryClient()
  const [mapZoom, setMapZoom] = useState(MAP_ZOOM)
  const [riskEnabled, setRiskEnabled] = useState(true)
  const [deleteMode, setDeleteMode] = useState(false)
  const [selectedParcelId, setSelectedParcelId] = useState<string | null>(null)

  const { data: parcels = [], isError: parcelsError, error: parcelsQueryError } = useParcels()
  const { data: crops = [], isError: cropsError, error: cropsQueryError } = useCrops()
  const riskQueries = useParcelRisks(riskEnabled ? parcels.map((parcel) => parcel.id) : [])
  const riskLevels = riskQueries.map((query) => (query.isError ? undefined : query.data?.level))
  const hasRiskErrors = riskQueries.some((query) => query.isError)
  const selectedParcelIndex = parcels.findIndex(({ id }) => id === selectedParcelId)
  const selectedParcel = parcels[selectedParcelIndex]
  const clearSelection = useCallback(() => setSelectedParcelId(null), [])
  const editor = useParcelEditing(parcels, clearSelection)
  const drawing = useParcelDrawing(parcels, editor.setDrawError, editor.refreshEditControl)
  const handleSelectParcel = useCallback(
    (id: string) => {
      if (!editor.interactionActive) setSelectedParcelId(id)
    },
    [editor.interactionActive],
  )

  const deleteParcelMutation = useDeleteParcel(async (deletedParcelId) => {
    setSelectedParcelId(null)
    setDeleteMode(false)
    queryClient.setQueryData<Parcel[]>(['parcels'], (currentParcels = []) =>
      currentParcels.filter(({ id }) => id !== deletedParcelId),
    )
    await queryClient.invalidateQueries({ queryKey: ['parcels'] })
    await queryClient.invalidateQueries({ queryKey: heatmapKeys.all })
  })

  return (
    <section className="map-page" aria-label="Map of Romania">
      <header className="page-heading map-heading">
        <div>
          <p className="eyebrow">YOUR FARM</p>
          <h1>Field map</h1>
          <p className="page-description">View your parcels and draw a boundary to add a field.</p>
        </div>
        <span className="parcel-count">
          {parcels.length} {parcels.length === 1 ? 'parcel' : 'parcels'}
        </span>
      </header>

      <MapNotices
        drawError={editor.drawError}
        parcelError={parcelsError ? parcelsQueryError : null}
        riskError={riskEnabled && hasRiskErrors}
        cropsError={cropsError ? cropsQueryError : null}
        createError={
          drawing.createParcelMutation.isError ? drawing.createParcelMutation.error : null
        }
      />

      <div className="map-frame">
        <MapCanvas
          parcels={parcels}
          riskLevels={riskLevels}
          riskEnabled={riskEnabled}
          selectedParcelId={selectedParcelId}
          mapZoom={mapZoom}
          onZoomChange={setMapZoom}
          onSelectParcel={handleSelectParcel}
          onPolygonCreated={drawing.handlePolygonCreated}
          editor={editor}
        />

        {selectedParcel && !editor.interactionActive && (
          <ParcelDetailsPanel
            parcel={selectedParcel}
            riskQuery={riskQueries[selectedParcelIndex]}
            riskEnabled={riskEnabled}
            deleteMode={deleteMode}
            deletePending={deleteParcelMutation.isPending}
            deleteError={deleteParcelMutation.error}
            onClose={() => setSelectedParcelId(null)}
            onCancelDelete={() => {
              setSelectedParcelId(null)
              setDeleteMode(false)
              deleteParcelMutation.reset()
            }}
            onDelete={() => deleteParcelMutation.mutate(selectedParcel.id)}
          />
        )}

        <div className="map-risk-toggle">
          <Toggle checked={riskEnabled} label="Risk map" onChange={setRiskEnabled} />
        </div>

        {riskEnabled && (
          <div className="map-risk-legend">
            <RiskLegend
              showNotModelled={riskLevels.includes('not_modelled')}
              showPending={riskLevels.some((level) => level === undefined)}
            />
          </div>
        )}

        <button
          className={`delete-mode-toggle${deleteMode ? ' delete-mode-active' : ''}`}
          type="button"
          title={deleteMode ? 'Exit parcel deletion mode' : 'Delete a parcel'}
          aria-label={deleteMode ? 'Exit parcel deletion mode' : 'Delete parcel mode'}
          aria-pressed={deleteMode}
          onClick={() => {
            setDeleteMode((active) => !active)
            setSelectedParcelId(null)
            deleteParcelMutation.reset()
          }}
        >
          {deleteMode ? (
            <svg aria-hidden="true" viewBox="0 0 24 24" focusable="false">
              <path d="M6 6l12 12M18 6 6 18" />
            </svg>
          ) : (
            <svg aria-hidden="true" viewBox="0 0 24 24" focusable="false">
              <path d="M4 7h16M9 7V4h6v3m3 0-1 13H7L6 7m4 3v6m4-6v6" />
            </svg>
          )}
        </button>

        {drawing.geometry && !cropsError && (
          <ParcelForm
            geometry={drawing.geometry}
            crops={crops}
            isPending={drawing.createParcelMutation.isPending}
            onSave={drawing.createParcelMutation.mutate}
          />
        )}
      </div>
    </section>
  )
}
