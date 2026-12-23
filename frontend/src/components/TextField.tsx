import { useId, type InputHTMLAttributes } from 'react'

interface TextFieldProps extends InputHTMLAttributes<HTMLInputElement> {
  error?: string
  label: string
}

export function TextField({ error, id, label, ...inputProps }: TextFieldProps) {
  const generatedId = useId()
  const inputId = id ?? generatedId
  const describedBy = [inputProps['aria-describedby'], error ? `${inputId}-error` : undefined]
    .filter(Boolean)
    .join(' ')

  return (
    <div className="text-field">
      <label className="text-field-label" htmlFor={inputId}>
        {label}
      </label>
      <input
        {...inputProps}
        aria-describedby={describedBy || undefined}
        aria-invalid={error ? true : inputProps['aria-invalid']}
        className={`text-field-control${error ? ' text-field-control-error' : ''}${inputProps.className ? ` ${inputProps.className}` : ''}`}
        id={inputId}
      />
      {error && (
        <span className="text-field-error" id={`${inputId}-error`} role="alert">
          {error}
        </span>
      )}
    </div>
  )
}
