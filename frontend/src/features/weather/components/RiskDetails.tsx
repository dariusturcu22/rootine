import type { UseQueryResult } from '@tanstack/react-query'
import { StatusChip, type StatusChipStatus } from '../../../components'
import { ApiError } from '../../../lib/apiClient'
import type { ParcelRisk, RiskLevel } from '../../../lib/apiClient'
import './RiskDetails.css'

const riskLabels: Record<RiskLevel, string> = {
  low: 'Low risk',
  medium: 'Moderate risk',
  high: 'High risk',
  not_modelled: 'Not modelled',
}

const riskLegendLabels: Record<RiskLevel, string> = {
  low: 'Low',
  medium: 'Moderate',
  high: 'High',
  not_modelled: 'Not modelled',
}

const riskStatuses: Record<RiskLevel, StatusChipStatus> = {
  low: 'low',
  medium: 'moderate',
  high: 'high',
  not_modelled: 'no-data',
}

function formatGeneratedAt(value: string): string {
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? 'Unknown'
    : date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

function getRiskErrorMessage(error: unknown): string {
  if (error instanceof ApiError && error.status === 404) {
    return 'This field is unavailable. It may have been removed.'
  }
  if (error instanceof ApiError && error.status === 501) {
    return 'Risk results are not available yet.'
  }
  return 'Unable to load risk for this field. Please try again.'
}

export function RiskLegend({
  showNotModelled = true,
  showPending = true,
}: {
  showNotModelled?: boolean
  showPending?: boolean
}) {
  return (
    <div className="risk-legend" aria-label="Risk level legend">
      {(['high', 'medium', 'low'] as const).map((level) => (
        <span className="risk-legend-item" key={level}>
          <span className={`risk-legend-swatch risk-legend-${level}`} aria-hidden="true" />
          {riskLegendLabels[level]}
        </span>
      ))}
      {showNotModelled && (
        <span className="risk-legend-item">
          <span className="risk-legend-swatch risk-legend-not_modelled" aria-hidden="true" />
          {riskLegendLabels.not_modelled}
        </span>
      )}
      {showPending && (
        <span className="risk-legend-item">
          <span className="risk-legend-swatch risk-legend-no-data" aria-hidden="true" />
          Pending or unavailable
        </span>
      )}
    </div>
  )
}

export function RiskLevelBadge({ level }: { level: RiskLevel }) {
  return <StatusChip status={riskStatuses[level]} label={riskLabels[level]} />
}

export function RiskParcelCard({
  query,
}: {
  query: UseQueryResult<ParcelRisk, Error> | undefined
}) {
  const risk: ParcelRisk | undefined = query?.isError ? undefined : query?.data

  return (
    <div className="risk-parcel-card">
      {!risk ? (
        <p
          className={`risk-no-result${query?.isError ? ' risk-no-result-error' : ''}`}
          role={query?.isError ? 'alert' : 'status'}
        >
          {query?.isError
            ? getRiskErrorMessage(query.error)
            : 'Loading the latest risk assessment...'}
        </p>
      ) : (
        <>
          {risk.level !== 'not_modelled' && (
            <div className="risk-index-block">
              <div className="risk-index-label">
                <span>Risk index</span>
                <strong>{risk.riskIndex}/100</strong>
              </div>
              <div
                className="risk-index-track"
                role="progressbar"
                aria-label="Risk index"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={risk.riskIndex}
              >
                <span
                  className={`risk-index-fill risk-index-fill-${risk.level}`}
                  style={{ width: `${Math.min(100, Math.max(0, risk.riskIndex))}%` }}
                />
              </div>
            </div>
          )}
          <p className="risk-reason">{risk.reason}</p>
          {risk.diseases.length > 0 && (
            <div className="risk-diseases">
              <h3>Disease risks</h3>
              {risk.diseases.map((disease) => (
                <div className="risk-disease-row" key={`${disease.disease}-${disease.model}`}>
                  <div>
                    <strong>{disease.disease.replaceAll('_', ' ')}</strong>
                    <span>{disease.model} model</span>
                  </div>
                  <span className={`disease-risk-badge disease-risk-${disease.level}`}>
                    {riskLabels[disease.level]}
                  </span>
                </div>
              ))}
            </div>
          )}
          <p className="risk-generated">
            Assessment generated <strong>{formatGeneratedAt(risk.generatedAt)}</strong>
          </p>
        </>
      )}
    </div>
  )
}
