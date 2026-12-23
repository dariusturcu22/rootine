import { useRef, type KeyboardEvent } from 'react'

export interface SegmentedSwitchOption {
  label: string
  value: string
}

interface SegmentedSwitchProps {
  label: string
  onChange: (value: string) => void
  options: SegmentedSwitchOption[]
  value: string
}

function getNextOptionIndex(currentIndex: number, direction: number, optionCount: number): number {
  return (currentIndex + direction + optionCount) % optionCount
}

export function SegmentedSwitch({ label, onChange, options, value }: SegmentedSwitchProps) {
  const optionRefs = useRef<Array<HTMLButtonElement | null>>([])

  function handleKeyDown(event: KeyboardEvent<HTMLButtonElement>, optionIndex: number) {
    if (options.length === 0) return

    let nextIndex: number | null = null
    if (event.key === 'ArrowRight' || event.key === 'ArrowDown') {
      nextIndex = getNextOptionIndex(optionIndex, 1, options.length)
    } else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') {
      nextIndex = getNextOptionIndex(optionIndex, -1, options.length)
    } else if (event.key === 'Home') {
      nextIndex = 0
    } else if (event.key === 'End') {
      nextIndex = options.length - 1
    }

    if (nextIndex !== null) {
      event.preventDefault()
      onChange(options[nextIndex].value)
      optionRefs.current[nextIndex]?.focus()
    }
  }

  return (
    <div aria-label={label} className="segmented-switch" role="radiogroup">
      {options.map((option, optionIndex) => (
        <button
          aria-checked={option.value === value}
          className="segmented-switch-option"
          key={option.value}
          onClick={() => onChange(option.value)}
          onKeyDown={(event) => handleKeyDown(event, optionIndex)}
          ref={(element) => {
            optionRefs.current[optionIndex] = element
          }}
          role="radio"
          tabIndex={option.value === value ? 0 : -1}
          type="button"
        >
          {option.label}
        </button>
      ))}
    </div>
  )
}
