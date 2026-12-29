import { useState } from 'react'
import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { Button, Dropdown, Modal, SegmentedSwitch, StatusChip, TextField, Toggle } from '../index'

function ControlledDropdown({ onChange }: { onChange: (value: string) => void }) {
  const [value, setValue] = useState('north')

  return (
    <Dropdown
      id="parcel"
      label="Parcel"
      onChange={(nextValue) => {
        onChange(nextValue)
        setValue(nextValue)
      }}
      options={[
        {
          description: 'Tomato',
          status: 'high',
          title: 'North field',
          value: 'north',
        },
        {
          description: 'Grape',
          status: 'moderate',
          title: 'Vineyard row',
          value: 'vineyard',
        },
      ]}
      value={value}
    />
  )
}

function ModalExample() {
  const [open, setOpen] = useState(false)

  return (
    <>
      <button onClick={() => setOpen(true)} type="button">
        Open dialog
      </button>
      <Modal onClose={() => setOpen(false)} open={open} title="Parcel details">
        <button type="button">Save parcel</button>
      </Modal>
    </>
  )
}

describe('shared components', () => {
  it('renders button variants and disabled state', () => {
    render(
      <>
        <Button>Primary</Button>
        <Button variant="secondary">Secondary</Button>
        <Button disabled variant="danger">
          Disabled danger
        </Button>
      </>,
    )

    expect(screen.getByRole('button', { name: 'Primary' })).toHaveClass('button-primary')
    expect(screen.getByRole('button', { name: 'Secondary' })).toHaveClass('button-secondary')
    expect(screen.getByRole('button', { name: 'Disabled danger' })).toHaveClass('button-danger')
    expect(screen.getByRole('button', { name: 'Disabled danger' })).toBeDisabled()
  })

  it('associates a text field error with its input', () => {
    render(<TextField error="Enter a valid email address." label="Email" />)

    expect(screen.getByLabelText('Email')).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByLabelText('Email')).toHaveAccessibleDescription(
      'Enter a valid email address.',
    )
    expect(screen.getByRole('alert')).toHaveTextContent('Enter a valid email address.')
  })

  it('renders each supported status chip', () => {
    render(
      <>
        <StatusChip status="high" />
        <StatusChip status="moderate" />
        <StatusChip status="low" />
        <StatusChip status="no-data" />
      </>,
    )

    expect(screen.getByText('High')).toBeInTheDocument()
    expect(screen.getByText('Moderate')).toBeInTheDocument()
    expect(screen.getByText('Low')).toBeInTheDocument()
    expect(screen.getByText('No data')).toBeInTheDocument()
  })

  it('updates the accessible toggle state', async () => {
    const onChange = vi.fn()
    const user = userEvent.setup()
    render(<Toggle checked={false} label="Email alerts" onChange={onChange} />)

    await user.click(screen.getByRole('switch', { name: 'Email alerts' }))

    expect(onChange).toHaveBeenCalledWith(true)
  })

  it('moves and selects a segmented switch option with the keyboard', async () => {
    const onChange = vi.fn()
    const user = userEvent.setup()
    render(
      <SegmentedSwitch
        label="Risk period"
        onChange={onChange}
        options={[
          { label: 'Monthly', value: 'monthly' },
          { label: 'Yearly', value: 'yearly' },
        ]}
        value="monthly"
      />,
    )

    screen.getByRole('radio', { name: 'Monthly' }).focus()
    await user.keyboard('{ArrowRight}')

    expect(onChange).toHaveBeenCalledWith('yearly')
    expect(screen.getByRole('radio', { name: 'Yearly' })).toHaveFocus()
  })

  it('opens the dropdown and selects a titled status row by keyboard', async () => {
    const onChange = vi.fn()
    const user = userEvent.setup()
    render(<ControlledDropdown onChange={onChange} />)

    await user.click(screen.getByRole('button', { name: /Parcel/ }))
    expect(screen.getByRole('listbox')).toBeInTheDocument()
    expect(
      screen.getByRole('option', { name: /Vineyard row.*Grape.*Moderate/ }),
    ).toBeInTheDocument()
    await user.keyboard('{ArrowDown}{Enter}')

    expect(onChange).toHaveBeenCalledWith('vineyard')
    expect(screen.queryByRole('listbox')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Vineyard row/ })).toBeInTheDocument()
  })

  it('renders dropdown options without a status chip when no status is provided', async () => {
    const user = userEvent.setup()
    render(
      <Dropdown
        id="parcel"
        label="Parcel"
        onChange={vi.fn()}
        options={[{ title: 'North field', description: 'Potato', value: 'north' }]}
        value="north"
      />,
    )

    await user.click(screen.getByRole('button', { name: /Parcel/ }))
    expect(screen.getByRole('option', { name: 'North field Potato' })).toBeInTheDocument()
    expect(screen.queryByText('No data')).not.toBeInTheDocument()
  })

  it('traps modal focus, closes on Escape, and restores focus', async () => {
    const user = userEvent.setup()
    render(<ModalExample />)
    const openButton = screen.getByRole('button', { name: 'Open dialog' })
    await user.click(openButton)

    expect(screen.getByRole('dialog', { name: 'Parcel details' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Close dialog' })).toHaveFocus()
    await user.tab({ shift: true })
    expect(screen.getByRole('button', { name: 'Save parcel' })).toHaveFocus()
    await user.tab()
    expect(screen.getByRole('button', { name: 'Close dialog' })).toHaveFocus()
    await user.keyboard('{Escape}')

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(openButton).toHaveFocus()
  })

  it('closes the dropdown on Escape and returns focus to its trigger', () => {
    render(
      <Dropdown
        id="crop"
        label="Crop"
        onChange={vi.fn()}
        options={[{ status: 'low', title: 'Tomato', value: 'tomato' }]}
        value=""
      />,
    )
    const trigger = screen.getByRole('button', { name: /Crop/ })
    fireEvent.click(trigger)
    fireEvent.keyDown(screen.getByRole('option', { name: /Tomato/ }), { key: 'Escape' })

    expect(screen.queryByRole('listbox')).not.toBeInTheDocument()
    expect(trigger).toHaveFocus()
  })
})
