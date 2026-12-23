import { useState } from 'react'
import {
  Button,
  Dropdown,
  type DropdownOption,
  Modal,
  SegmentedSwitch,
  StatusChip,
  TextField,
  Toggle,
} from '../components'
import './ComponentGalleryPage.css'

const colorTokens = [
  { name: 'Green', variable: '--color-green', purpose: 'Actions' },
  { name: 'Bark', variable: '--color-bark', purpose: 'Navigation' },
  { name: 'Danger', variable: '--color-danger', purpose: 'Urgent actions' },
  { name: 'Ink', variable: '--color-ink', purpose: 'Main text' },
  { name: 'Muted', variable: '--color-muted', purpose: 'Secondary text' },
  { name: 'Page', variable: '--color-page', purpose: 'Page surface' },
  { name: 'Mint', variable: '--color-light-green', purpose: 'Accent' },
  { name: 'High', variable: '--color-risk-high', purpose: 'High risk' },
  { name: 'Moderate', variable: '--color-risk-medium', purpose: 'Moderate risk' },
  { name: 'Low', variable: '--color-risk-low', purpose: 'Low risk' },
]

const parcelOptions: DropdownOption[] = [
  {
    description: 'Potato',
    status: 'high',
    title: 'North field',
    value: 'north',
  },
  {
    description: 'Tomato',
    status: 'moderate',
    title: 'Greenhouse A',
    value: 'greenhouse',
  },
  {
    description: 'Grape',
    status: 'high',
    title: 'Vineyard row',
    value: 'vineyard',
  },
]

function getColorTokenHex(variable: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(variable).trim().toUpperCase()
}

export function ComponentGalleryPage() {
  const [toggleEnabled, setToggleEnabled] = useState(true)
  const [selectedPeriod, setSelectedPeriod] = useState('monthly')
  const [selectedParcel, setSelectedParcel] = useState('greenhouse')
  const [isModalOpen, setIsModalOpen] = useState(false)

  return (
    <main className="component-gallery">
      <header className="component-gallery-heading">
        <p className="component-gallery-eyebrow">ROOTINE UI KIT</p>
        <h1>Shared components</h1>
        <p>Design tokens and interactive building blocks for upcoming screens.</p>
      </header>

      <section aria-label="Color tokens" className="component-gallery-tokens">
        {colorTokens.map((token) => (
          <div className="component-gallery-token" key={token.variable}>
            <span
              aria-hidden="true"
              className="component-gallery-token-swatch"
              style={{ backgroundColor: `var(${token.variable})` }}
            />
            <strong>{token.name}</strong>
            <code className="component-gallery-token-code">{getColorTokenHex(token.variable)}</code>
            <span>{token.purpose}</span>
          </div>
        ))}
      </section>

      <div className="component-gallery-grid">
        <section aria-labelledby="gallery-actions-title" className="component-gallery-card">
          <h2 id="gallery-actions-title">Actions and status</h2>
          <div className="component-gallery-stack">
            <Button>Primary</Button>
            <Button variant="secondary">Secondary</Button>
            <Button variant="danger">Danger</Button>
            <Button disabled>Disabled</Button>
          </div>
          <h3>Status</h3>
          <div className="component-gallery-inline">
            <StatusChip status="high" />
            <StatusChip status="moderate" />
            <StatusChip status="low" />
            <StatusChip status="no-data" />
          </div>
          <h3>Switch between views</h3>
          <SegmentedSwitch
            label="Billing period"
            onChange={setSelectedPeriod}
            options={[
              { label: 'Monthly', value: 'monthly' },
              { label: 'Yearly, 25% off', value: 'yearly' },
            ]}
            value={selectedPeriod}
          />
        </section>

        <section aria-labelledby="gallery-inputs-title" className="component-gallery-card">
          <h2 id="gallery-inputs-title">Inputs</h2>
          <div className="component-gallery-stack">
            <TextField label="Empty" placeholder="Placeholder" />
            <TextField label="Filled" readOnly value="North field" />
            <TextField
              error="Enter a full email address."
              label="Error"
              readOnly
              type="email"
              value="ana@"
            />
            <Toggle checked={toggleEnabled} label="Toggle" onChange={setToggleEnabled} />
          </div>
        </section>

        <section aria-labelledby="gallery-dropdown-title" className="component-gallery-card">
          <h2 id="gallery-dropdown-title">Dropdown</h2>
          <p className="component-gallery-hint">
            Open the control to inspect its keyboard-accessible rows.
          </p>
          <Dropdown
            id="gallery-parcel"
            label="Parcel"
            onChange={setSelectedParcel}
            options={parcelOptions}
            value={selectedParcel}
          />
          <h3>Modal</h3>
          <Button onClick={() => setIsModalOpen(true)} variant="secondary">
            Open modal
          </Button>
          <Modal onClose={() => setIsModalOpen(false)} open={isModalOpen} title="Component preview">
            <p>This modal traps focus and closes with Escape.</p>
            <Button onClick={() => setIsModalOpen(false)}>Done</Button>
          </Modal>
        </section>
      </div>
    </main>
  )
}
