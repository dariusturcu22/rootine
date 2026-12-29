export function MapNotices({
  drawError,
  parcelError,
  riskError,
  cropsError,
  createError,
}: {
  drawError: string | null
  parcelError: Error | null
  riskError: boolean
  cropsError: Error | null
  createError: Error | null
}) {
  if (!drawError && !parcelError && !riskError && !cropsError && !createError) return null

  return (
    <div className="map-notices" role="region" aria-label="Map messages" tabIndex={0}>
      {drawError && (
        <p className="feedback-message feedback-error" role="alert">
          {drawError}
        </p>
      )}
      {parcelError && (
        <p className="feedback-message feedback-error" role="alert">
          Unable to load parcels. Please try again.
        </p>
      )}
      {riskError && (
        <p className="feedback-message feedback-error" role="alert">
          Some field risks could not be loaded. Select a field for details.
        </p>
      )}
      {cropsError && (
        <p className="feedback-message feedback-error" role="alert">
          Unable to load crops. Please try again.
        </p>
      )}
      {createError && (
        <p className="feedback-message feedback-error" role="alert">
          Unable to save parcel. Please try again.
        </p>
      )}
    </div>
  )
}
