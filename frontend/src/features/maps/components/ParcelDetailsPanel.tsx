import type { UseQueryResult } from '@tanstack/react-query'
import { Link } from 'react-router'
import type { Parcel, ParcelRisk } from '../../../lib/apiClient'
import { RiskLevelBadge, RiskParcelCard } from '../../weather/components/RiskDetails'

export function ParcelDetailsPanel({
  parcel,
  riskQuery,
  riskEnabled,
  deleteMode,
  deletePending,
  deleteError,
  onClose,
  onCancelDelete,
  onDelete,
}: {
  parcel: Parcel
  riskQuery: UseQueryResult<ParcelRisk, Error> | undefined
  riskEnabled: boolean
  deleteMode: boolean
  deletePending: boolean
  deleteError: Error | null
  onClose: () => void
  onCancelDelete: () => void
  onDelete: () => void
}) {
  return (
    <aside className="parcel-details-panel" aria-label="Field details">
      <button
        className="parcel-details-close"
        type="button"
        aria-label="Close field details"
        onClick={onClose}
      >
        ×
      </button>
      <div className="parcel-card" role="region" aria-label="Field information" tabIndex={0}>
        <div className="parcel-details-header">
          <div>
            <h2>{parcel.name}</h2>
            {!deleteMode && (
              <p className="parcel-crop">
                Crop <strong>{parcel.crop}</strong>
              </p>
            )}
          </div>
          {!deleteMode && riskEnabled && !riskQuery?.isError && riskQuery?.data && (
            <RiskLevelBadge level={riskQuery.data.level} />
          )}
        </div>
        {deleteMode ? (
          <>
            <p className="parcel-delete-question">Are you sure you want to delete this parcel?</p>
            <div className="parcel-delete-actions">
              <button className="parcel-cancel-delete" type="button" onClick={onCancelDelete}>
                Cancel
              </button>
              <button
                className="parcel-confirm-delete"
                type="button"
                disabled={deletePending}
                onClick={onDelete}
              >
                {deletePending ? 'Deleting...' : 'Delete parcel'}
              </button>
            </div>
            {deleteError && (
              <p className="feedback-message feedback-error" role="alert">
                Unable to delete parcel. Please try again.
              </p>
            )}
          </>
        ) : (
          riskEnabled && <RiskParcelCard query={riskQuery} />
        )}
      </div>
      {!deleteMode && (
        <Link
          className="parcel-diagnosis-link"
          to={`/diagnosis?parcelId=${encodeURIComponent(parcel.id)}`}
        >
          Diagnose a leaf
        </Link>
      )}
    </aside>
  )
}
