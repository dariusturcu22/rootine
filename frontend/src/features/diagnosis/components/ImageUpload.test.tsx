import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ComponentProps } from 'react'
import { createDiagnosis, type Diagnosis } from '../../../lib/apiClient'
import { ImageUpload } from './ImageUpload'

vi.mock('../../../lib/apiClient', async () => {
  const actual =
    await vi.importActual<typeof import('../../../lib/apiClient')>('../../../lib/apiClient')

  return {
    ...actual,
    createDiagnosis: vi.fn(),
  }
})

function renderImageUpload(props?: Partial<ComponentProps<typeof ImageUpload>>) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })

  return render(
    <QueryClientProvider client={queryClient}>
      <ImageUpload
        parcelId="parcel-1"
        parcelName="North field"
        onResultChange={vi.fn()}
        {...props}
      />
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:leaf-preview')
  vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined)
})

afterEach(() => {
  vi.restoreAllMocks()
})

describe('ImageUpload validation', () => {
  it('disables submission until an image is selected', () => {
    renderImageUpload()

    expect(screen.getByRole('button', { name: 'Submit for diagnosis' })).toBeDisabled()
  })

  it('shows photo tips before an image is selected', () => {
    renderImageUpload()

    expect(screen.getByRole('heading', { name: 'Photo tips' })).toBeInTheDocument()
    expect(screen.getByText('Photograph one leaf at a time.')).toBeInTheDocument()
    expect(screen.getByText('Use good, even light.')).toBeInTheDocument()
    expect(screen.getByText('Move close enough to show the leaf clearly.')).toBeInTheDocument()
  })

  it('rejects unsupported image formats', async () => {
    const user = userEvent.setup({ applyAccept: false })
    const file = new File(['not an image'], 'leaf.gif', { type: 'image/gif' })

    renderImageUpload()

    await user.upload(screen.getByLabelText(/Browse files or take a photo/), file)

    expect(screen.getByRole('alert')).toHaveTextContent('Please select a JPEG or PNG image.')
    expect(screen.getByRole('button', { name: 'Submit for diagnosis' })).toBeDisabled()
    expect(createDiagnosis).not.toHaveBeenCalled()
  })

  it('rejects images larger than 10 MB before submitting', async () => {
    const user = userEvent.setup()
    const oversizedImage = new File([new Uint8Array(10 * 1024 * 1024 + 1)], 'large-leaf.png', {
      type: 'image/png',
    })

    renderImageUpload()

    await user.upload(screen.getByLabelText(/Browse files or take a photo/), oversizedImage)

    expect(screen.getByRole('alert')).toHaveTextContent('The image must be 10 MB or smaller.')
    expect(screen.getByRole('button', { name: 'Submit for diagnosis' })).toBeDisabled()
    expect(createDiagnosis).not.toHaveBeenCalled()
  })
})

describe('ImageUpload results', () => {
  it('shows a preview and diagnosis after submitting a valid image', async () => {
    const user = userEvent.setup()
    const file = new File(['leaf image'], 'leaf.png', { type: 'image/png' })
    vi.mocked(createDiagnosis).mockResolvedValue({
      id: 'diagnosis-1',
      parcelId: 'parcel-1',
      status: 'confident',
      crop: 'potato',
      cropCheck: 'ok',
      topPredictions: [
        {
          label: 'potato_early_blight',
          disease: 'early_blight',
          probability: 0.92,
        },
      ],
      supportLevel: 'lab_only',
      modelVersion: 'plant-v1',
      createdAt: '2026-11-02T17:00:00Z',
    })

    renderImageUpload()

    await user.upload(screen.getByLabelText(/Browse files or take a photo/), file)

    expect(screen.getByAltText('Selected leaf preview')).toHaveAttribute('src', 'blob:leaf-preview')

    await user.click(screen.getByRole('button', { name: 'Submit for diagnosis' }))

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Most likely diseases' })).toBeInTheDocument()
    })
    expect(screen.getByText('early blight')).toBeInTheDocument()
    expect(screen.getByText(/Analyzed leaf from/)).toHaveTextContent('North field')
    expect(screen.getByText('Confident')).toBeInTheDocument()
    expect(screen.queryByText(/model estimates, not a confirmed diagnosis/)).not.toBeInTheDocument()
    expect(screen.getByRole('progressbar', { name: 'early blight confidence' })).toHaveAttribute(
      'aria-valuenow',
      '92',
    )
    expect(createDiagnosis).toHaveBeenCalledWith(file, 'parcel-1')
  })

  it('shows each returned prediction with its confidence bar', async () => {
    const user = userEvent.setup()
    vi.mocked(createDiagnosis).mockResolvedValue({
      id: 'diagnosis-2',
      parcelId: 'parcel-1',
      status: 'confident',
      crop: 'potato',
      cropCheck: 'ok',
      topPredictions: [
        { label: 'potato_early_blight', disease: 'early_blight', probability: 0.78 },
        { label: 'potato_late_blight', disease: 'late_blight', probability: 0.12 },
        { label: 'potato_healthy', disease: 'healthy', probability: 0.1 },
      ],
      supportLevel: 'lab_only',
      modelVersion: 'plant-v1',
      createdAt: '2026-11-02T17:00:00Z',
    })
    renderImageUpload()

    await user.upload(
      screen.getByLabelText(/Browse files or take a photo/),
      new File(['leaf image'], 'leaf.png', { type: 'image/png' }),
    )
    await user.click(screen.getByRole('button', { name: 'Submit for diagnosis' }))

    expect(await screen.findAllByRole('progressbar')).toHaveLength(3)
    expect(screen.getByRole('progressbar', { name: 'early blight confidence' })).toHaveAttribute(
      'aria-valuenow',
      '78',
    )
    expect(screen.getByRole('progressbar', { name: 'late blight confidence' })).toHaveAttribute(
      'aria-valuenow',
      '12',
    )
    expect(screen.getByRole('progressbar', { name: 'healthy confidence' })).toHaveAttribute(
      'aria-valuenow',
      '10',
    )
  })
})

describe('diagnosis feedback', () => {
  it.each([
    {
      status: 'unsure',
      message: 'The model is unsure. Try a clear, well-lit close-up of a single leaf.',
    },
    {
      status: 'invalid_image',
      message: 'Upload a clear JPEG or PNG photo showing a single leaf.',
    },
    {
      status: 'crop_not_supported',
      message: 'Diagnosis is not available for this crop.',
    },
  ] satisfies Array<{ status: Diagnosis['status']; message: string }>)(
    'explains the $status result and handles a missing crop',
    async ({ status, message }) => {
      const user = userEvent.setup()
      vi.mocked(createDiagnosis).mockResolvedValue({
        id: 'diagnosis-status',
        parcelId: 'parcel-1',
        status,
        crop: null,
        cropCheck: null,
        topPredictions: [],
        supportLevel: 'not_supported',
        modelVersion: 'plant-v1',
        createdAt: '2026-11-02T17:00:00Z',
      })

      renderImageUpload()
      await user.upload(
        screen.getByLabelText(/Browse files or take a photo/),
        new File(['leaf image'], 'leaf.png', { type: 'image/png' }),
      )
      await user.click(screen.getByRole('button', { name: 'Submit for diagnosis' }))

      expect(await screen.findByText(message)).toBeInTheDocument()
      expect(screen.getByText('Crop not identified')).toBeInTheDocument()
    },
  )

  it('explains when the photo does not match the selected crop', async () => {
    const user = userEvent.setup()
    vi.mocked(createDiagnosis).mockResolvedValue({
      id: 'diagnosis-mismatch',
      parcelId: 'parcel-1',
      status: 'confident',
      crop: 'tomato',
      cropCheck: 'mismatch',
      topPredictions: [
        {
          label: 'tomato_early_blight',
          disease: 'early_blight',
          probability: 0.92,
        },
      ],
      supportLevel: 'lab_only',
      modelVersion: 'plant-v1',
      createdAt: '2026-11-02T17:00:00Z',
    })

    renderImageUpload()
    await user.upload(
      screen.getByLabelText(/Browse files or take a photo/),
      new File(['leaf image'], 'leaf.png', { type: 'image/png' }),
    )
    await user.click(screen.getByRole('button', { name: 'Submit for diagnosis' }))

    expect(
      await screen.findByText(/This photo does not look like the crop selected for this parcel/),
    ).toBeInTheDocument()
    expect(screen.getByText('Crop mismatch')).toBeInTheDocument()
    expect(screen.queryByText('Confident')).not.toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Most likely diseases' })).not.toBeInTheDocument()
    expect(screen.queryByRole('progressbar')).not.toBeInTheDocument()
    expect(screen.queryByText('early blight')).not.toBeInTheDocument()
  })
})

describe('ImageUpload review reset', () => {
  it('returns to a fresh upload when starting a new review', async () => {
    const user = userEvent.setup()
    vi.mocked(createDiagnosis).mockResolvedValue({
      id: 'diagnosis-3',
      parcelId: 'parcel-1',
      status: 'confident',
      crop: 'potato',
      cropCheck: 'ok',
      topPredictions: [],
      supportLevel: 'lab_only',
      modelVersion: 'plant-v1',
      createdAt: '2026-11-02T17:00:00Z',
    })
    const onResultChange = vi.fn()
    renderImageUpload({ onResultChange })

    await user.upload(
      screen.getByLabelText(/Browse files or take a photo/),
      new File(['leaf image'], 'leaf.png', { type: 'image/png' }),
    )
    await user.click(screen.getByRole('button', { name: 'Submit for diagnosis' }))
    await user.click(await screen.findByRole('button', { name: 'New review' }))

    expect(screen.getByRole('heading', { name: 'Add a leaf photo' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Most likely diseases' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Submit for diagnosis' })).toBeDisabled()
    expect(onResultChange).toHaveBeenLastCalledWith(false)
  })
})
