interface ToggleProps {
  checked: boolean
  disabled?: boolean
  label: string
  name?: string
  onChange: (checked: boolean) => void
}

export function Toggle({ checked, disabled = false, label, name, onChange }: ToggleProps) {
  return (
    <label className="toggle">
      <input
        checked={checked}
        className="toggle-input"
        disabled={disabled}
        name={name}
        onChange={(event) => onChange(event.currentTarget.checked)}
        role="switch"
        type="checkbox"
      />
      <span className="toggle-label">{label}</span>
      <span aria-hidden="true" className="toggle-track">
        <span className="toggle-thumb" />
      </span>
    </label>
  )
}
