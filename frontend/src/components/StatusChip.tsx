export type StatusChipStatus = 'high' | 'moderate' | 'low' | 'no-data'

interface StatusChipProps {
  className?: string
  label?: string
  status: StatusChipStatus
}

const defaultLabels: Record<StatusChipStatus, string> = {
  high: 'High',
  moderate: 'Moderate',
  low: 'Low',
  'no-data': 'No data',
}

export function StatusChip({ className = '', label, status }: StatusChipProps) {
  return (
    <span
      className={`status-chip status-chip-${status}${className ? ` ${className}` : ''}`}
      data-status={status}
    >
      <span aria-hidden="true" className="status-chip-dot" />
      {label ?? defaultLabels[status]}
    </span>
  )
}
