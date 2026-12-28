import type { RiskLevel } from '../../../lib/apiClient'

export const PARCEL_PATH_OPTIONS = {
  color: 'var(--color-green)',
  fillColor: 'var(--color-light-green)',
  fillOpacity: 0.55,
}

export const RISK_LEVEL_COLORS: Record<RiskLevel, string> = {
  low: 'var(--color-risk-low)',
  medium: 'var(--color-risk-medium)',
  high: 'var(--color-risk-high)',
  not_modelled: 'var(--color-risk-unavailable)',
}
