import { useEffect, useRef, useState, type FocusEvent, type KeyboardEvent } from 'react'
import { StatusChip, type StatusChipStatus } from './StatusChip'

export interface DropdownOption {
  description?: string
  status?: StatusChipStatus
  title: string
  value: string
}

interface DropdownProps {
  disabled?: boolean
  id: string
  label: string
  onChange: (value: string) => void
  options: DropdownOption[]
  placeholder?: string
  value: string
}

function getInitialOptionIndex(options: DropdownOption[], value: string): number {
  const selectedIndex = options.findIndex((option) => option.value === value)
  return selectedIndex === -1 ? 0 : selectedIndex
}

function getNextOptionIndex(currentIndex: number, key: string, optionCount: number): number {
  if (key === 'Home') return 0
  if (key === 'End') return optionCount - 1
  const direction = key === 'ArrowDown' ? 1 : -1
  return (currentIndex + direction + optionCount) % optionCount
}

export function Dropdown({
  disabled = false,
  id,
  label,
  onChange,
  options,
  placeholder = 'Select an option',
  value,
}: DropdownProps) {
  const [isOpen, setIsOpen] = useState(false)
  const [activeIndex, setActiveIndex] = useState(() => getInitialOptionIndex(options, value))
  const triggerRef = useRef<HTMLButtonElement>(null)
  const optionRefs = useRef<Array<HTMLDivElement | null>>([])
  const selectedOption = options.find((option) => option.value === value)

  useEffect(() => {
    if (isOpen) optionRefs.current[activeIndex]?.focus()
  }, [activeIndex, isOpen])

  function openDropdown() {
    setActiveIndex(getInitialOptionIndex(options, value))
    setIsOpen(true)
  }

  function closeDropdown(restoreFocus: boolean) {
    setIsOpen(false)
    if (restoreFocus) triggerRef.current?.focus()
  }

  function selectOption(option: DropdownOption) {
    onChange(option.value)
    closeDropdown(true)
  }

  function handleTriggerKeyDown(event: KeyboardEvent<HTMLButtonElement>) {
    if (!isOpen && (event.key === 'ArrowDown' || event.key === 'ArrowUp')) {
      event.preventDefault()
      openDropdown()
    }
  }

  function handleOptionKeyDown(event: KeyboardEvent<HTMLDivElement>, optionIndex: number) {
    if (event.key === 'Escape') {
      event.preventDefault()
      closeDropdown(true)
    } else if (options.length > 0 && ['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) {
      event.preventDefault()
      setActiveIndex(getNextOptionIndex(optionIndex, event.key, options.length))
    } else if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      const option = options[optionIndex]
      if (option) selectOption(option)
    }
  }

  function handleBlur(event: FocusEvent<HTMLDivElement>) {
    const nextFocus = event.relatedTarget
    if (!(nextFocus instanceof Node) || !event.currentTarget.contains(nextFocus)) {
      closeDropdown(false)
    }
  }

  return (
    <div className="dropdown" onBlur={handleBlur}>
      <span className="dropdown-label" id={`${id}-label`}>
        {label}
      </span>
      <button
        aria-controls={isOpen ? `${id}-options` : undefined}
        aria-expanded={isOpen}
        aria-haspopup="listbox"
        aria-labelledby={`${id}-label ${id}-value`}
        className="dropdown-trigger"
        disabled={disabled}
        id={id}
        onClick={() => (isOpen ? closeDropdown(false) : openDropdown())}
        onKeyDown={handleTriggerKeyDown}
        ref={triggerRef}
        type="button"
      >
        <span id={`${id}-value`}>{selectedOption?.title ?? placeholder}</span>
        <span aria-hidden="true" className={`dropdown-chevron${isOpen ? ' is-open' : ''}`}>
          ▾
        </span>
      </button>
      {isOpen && (
        <div
          aria-labelledby={`${id}-label`}
          className="dropdown-options"
          id={`${id}-options`}
          role="listbox"
        >
          {options.map((option, optionIndex) => (
            <div
              aria-selected={option.value === value}
              className="dropdown-option"
              key={option.value}
              onClick={() => selectOption(option)}
              onKeyDown={(event) => handleOptionKeyDown(event, optionIndex)}
              ref={(element) => {
                optionRefs.current[optionIndex] = element
              }}
              role="option"
              tabIndex={activeIndex === optionIndex ? 0 : -1}
            >
              <span className="dropdown-option-copy">
                <span className="dropdown-option-title">{option.title}</span>
                {option.description && (
                  <>
                    {' '}
                    <span className="dropdown-option-description">{option.description}</span>
                  </>
                )}
              </span>
              {option.status && (
                <>
                  {' '}
                  <StatusChip status={option.status} />
                </>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
