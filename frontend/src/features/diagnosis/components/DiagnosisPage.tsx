import { useState } from 'react'
import { Dropdown } from '../../../components'
import { useParcels } from '../../maps/api/hooks'
import { ImageUpload } from './ImageUpload'
import './DiagnosisPage.css'

export function DiagnosisPage() {
  const [selectedParcelId, setSelectedParcelId] = useState(
    () => new URLSearchParams(window.location.search).get('parcelId') ?? '',
  )
  const [hasResult, setHasResult] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const { data: parcels = [], isPending, isError } = useParcels()

  if (isPending) {
    return (
      <section className="diagnosis-page">
        <p className="eyebrow">CROP HEALTH</p>
        <h1>Leaf diagnosis</h1>
        <p className="diagnosis-status" role="status">
          Loading your parcels...
        </p>
      </section>
    )
  }

  if (isError) {
    return (
      <section className="diagnosis-page">
        <p className="eyebrow">CROP HEALTH</p>
        <h1>Leaf diagnosis</h1>
        <p className="feedback-message feedback-error" role="alert">
          Unable to load parcels. Please try again.
        </p>
      </section>
    )
  }

  if (parcels.length === 0) {
    return (
      <section className="diagnosis-page">
        <header className="page-heading">
          <div>
            <p className="eyebrow">CROP HEALTH</p>
            <h1>Leaf diagnosis</h1>
            <p className="page-description">
              Upload a clear leaf photo to check for common crop diseases.
            </p>
          </div>
        </header>
        <div className="empty-state">
          <span className="empty-state-mark" aria-hidden="true">
            +
          </span>
          <h2>Start with a field parcel</h2>
          <p>Create a parcel on the map before submitting a diagnosis.</p>
        </div>
      </section>
    )
  }

  const activeParcelId = parcels.some(({ id }) => id === selectedParcelId)
    ? selectedParcelId
    : (parcels[0]?.id ?? '')

  const activeParcel = parcels.find(({ id }) => id === activeParcelId)

  return (
    <section className="diagnosis-page">
      <header className="page-heading">
        <div>
          <h1>Leaf diagnosis</h1>
          <p className="page-description diagnosis-description-desktop">
            Pick the parcel, add a photo.
          </p>
          <p className="page-description diagnosis-description-mobile">
            For a clear result, photograph one leaf, close up, in even light.
          </p>
        </div>
      </header>

      <div className={`diagnosis-card${hasResult ? ' diagnosis-card-result' : ''}`}>
        {!hasResult && (
          <Dropdown
            id="diagnosis-parcel"
            label="Parcel"
            value={activeParcelId}
            disabled={isSubmitting}
            onChange={setSelectedParcelId}
            options={parcels.map((parcel) => ({
              value: parcel.id,
              title: `${parcel.name} · ${parcel.crop.charAt(0).toUpperCase()}${parcel.crop.slice(1)}`,
            }))}
          />
        )}
        {activeParcel && (
          <ImageUpload
            parcelId={activeParcel.id}
            parcelName={activeParcel.name}
            onResultChange={setHasResult}
            onSubmittingChange={setIsSubmitting}
          />
        )}
      </div>
    </section>
  )
}
