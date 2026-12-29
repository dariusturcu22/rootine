import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, createDiagnosis, type Diagnosis } from '../../../lib/apiClient'
import { server } from '../../../test/msw/server'
import { DiagnosisPage } from './DiagnosisPage'

vi.mock('../../../lib/apiClient', async () => {
  const actual =
    await vi.importActual<typeof import('../../../lib/apiClient')>('../../../lib/apiClient')

  return {
    ...actual,
    createDiagnosis: vi.fn(),
  }
})

function renderDiagnosisPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })

  return render(
    <QueryClientProvider client={queryClient}>
      <DiagnosisPage />
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  vi.resetAllMocks()
})

afterEach(() => {
  window.history.replaceState(null, '', '/')
})

describe('DiagnosisPage', () => {
  it('preselects and submits a diagnosis for the parcel from the URL', async () => {
    const user = userEvent.setup()
    window.history.replaceState(
      null,
      '',
      '/diagnosis?parcelId=3b241101-e2bb-4255-8caf-4136c566a962',
    )
    let releaseResponse = () => {}
    const responseGate = new Promise<void>((resolve) => {
      releaseResponse = resolve
    })
    const diagnosis: Diagnosis = {
      id: 'diagnosis-1',
      parcelId: '3b241101-e2bb-4255-8caf-4136c566a962',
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
    }
    vi.mocked(createDiagnosis).mockImplementation(async () => {
      await responseGate
      return diagnosis
    })
    renderDiagnosisPage()

    expect(
      await screen.findByRole('button', { name: 'Parcel North field · Potato' }),
    ).toBeInTheDocument()
    const file = new File(['leaf image'], 'leaf.png', { type: 'image/png' })
    await user.upload(screen.getByLabelText('Choose a photo'), file)
    await user.click(screen.getByRole('button', { name: 'Check this leaf' }))

    try {
      expect(screen.getByRole('button', { name: 'Parcel North field · Potato' })).toBeDisabled()
      expect(createDiagnosis).toHaveBeenCalledWith(file, '3b241101-e2bb-4255-8caf-4136c566a962')
    } finally {
      releaseResponse()
    }

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Most likely diseases' })).toBeInTheDocument()
    })
    expect(screen.getByText(/Analyzed leaf from/)).toHaveTextContent('North field')
    expect(screen.queryByRole('button', { name: /Parcel/ })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'New review' })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'New review' }))
    expect(screen.getByRole('button', { name: 'Parcel North field · Potato' })).toBeEnabled()
  })

  it.each(['/diagnosis', '/diagnosis?parcelId=missing'])(
    'falls back to the first parcel and allows keyboard selection for %s',
    async (url) => {
      const user = userEvent.setup()
      window.history.replaceState(null, '', url)
      renderDiagnosisPage()

      const parcelSelect = await screen.findByRole('button', {
        name: 'Parcel South field · Tomato',
      })
      await user.click(parcelSelect)
      expect(screen.queryByText('No data')).not.toBeInTheDocument()
      await user.keyboard('{ArrowDown}{Enter}')

      expect(screen.getByRole('button', { name: 'Parcel North field · Potato' })).toHaveFocus()
    },
  )

  it('reenables the parcel selection and shows a friendly message after a failed upload', async () => {
    const user = userEvent.setup()
    vi.mocked(createDiagnosis).mockRejectedValue(
      new ApiError(503, 'Request failed with status 503'),
    )
    renderDiagnosisPage()

    await screen.findByRole('button', { name: 'Parcel South field · Tomato' })
    await user.upload(
      screen.getByLabelText('Choose a photo'),
      new File(['leaf image'], 'leaf.png', { type: 'image/png' }),
    )
    await user.click(screen.getByRole('button', { name: 'Check this leaf' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Unable to submit the image. Please try again.',
    )
    expect(screen.getByRole('button', { name: 'Parcel South field · Tomato' })).toBeEnabled()
    expect(screen.getByRole('button', { name: 'Check this leaf' })).toBeEnabled()
  })

  it('shows a friendly message when parcels cannot be loaded', async () => {
    server.use(http.get('*/api/parcels', () => new HttpResponse('Server error', { status: 503 })))
    renderDiagnosisPage()

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Unable to load parcels. Please try again.',
    )
  })
})
