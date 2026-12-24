import { useEffect, useId, useRef, type KeyboardEvent, type ReactNode } from 'react'
import { Button } from './Button'

const FOCUSABLE_ELEMENTS =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"]), [contenteditable="true"]'

interface ModalProps {
  className?: string
  children: ReactNode
  closeLabel?: string
  onClose: () => void
  open: boolean
  title: string
}

function focusFirstElement(dialog: HTMLDivElement) {
  const firstElement = dialog.querySelector<HTMLElement>(FOCUSABLE_ELEMENTS)
  const focusTarget = firstElement ?? dialog
  focusTarget.focus()
}

function trapDialogFocus(event: KeyboardEvent<HTMLDivElement>, dialog: HTMLDivElement) {
  if (event.key !== 'Tab') return

  const focusableElements = Array.from(dialog.querySelectorAll<HTMLElement>(FOCUSABLE_ELEMENTS))
  const firstElement = focusableElements[0]
  const lastElement = focusableElements[focusableElements.length - 1]

  if (!firstElement || !lastElement) {
    event.preventDefault()
    dialog.focus()
  } else if (
    event.shiftKey &&
    (document.activeElement === firstElement || !dialog.contains(document.activeElement))
  ) {
    event.preventDefault()
    lastElement.focus()
  } else if (
    !event.shiftKey &&
    (document.activeElement === lastElement || !dialog.contains(document.activeElement))
  ) {
    event.preventDefault()
    firstElement.focus()
  }
}

export function Modal({
  children,
  className = '',
  closeLabel = 'Close dialog',
  onClose,
  open,
  title,
}: ModalProps) {
  const dialogRef = useRef<HTMLDivElement>(null)
  const titleId = useId()

  useEffect(() => {
    const dialog = dialogRef.current
    if (!open || !dialog) return

    const previouslyFocused = document.activeElement
    focusFirstElement(dialog)

    function keepFocusInside(event: Event) {
      const activeDialog = dialogRef.current
      if (activeDialog && event.target instanceof Node && !activeDialog.contains(event.target)) {
        focusFirstElement(activeDialog)
      }
    }

    document.addEventListener('focusin', keepFocusInside)
    return () => {
      document.removeEventListener('focusin', keepFocusInside)
      if (previouslyFocused instanceof HTMLElement && previouslyFocused.isConnected) {
        previouslyFocused.focus()
      }
    }
  }, [open])

  function handleKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const dialog = dialogRef.current
    if (!dialog) return

    if (event.key === 'Escape') {
      event.preventDefault()
      onClose()
    } else {
      trapDialogFocus(event, dialog)
    }
  }

  if (!open) return null

  return (
    <div className="modal-backdrop">
      <div
        aria-labelledby={titleId}
        aria-modal="true"
        className={`modal-dialog${className ? ` ${className}` : ''}`}
        onKeyDown={handleKeyDown}
        ref={dialogRef}
        role="dialog"
        tabIndex={-1}
      >
        <header className="modal-header">
          <h2 className="modal-title" id={titleId}>
            {title}
          </h2>
          <Button
            aria-label={closeLabel}
            className="modal-close"
            onClick={onClose}
            variant="secondary"
          >
            <span aria-hidden="true">×</span>
          </Button>
        </header>
        <div className="modal-content">{children}</div>
      </div>
    </div>
  )
}
