import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { MemoryRouter, useLocation } from 'react-router'
import { afterEach, describe, expect, it } from 'vitest'
import { useAuthStore } from '../../auth/store/authStore'
import { server } from '../../../test/msw/server'
import { ProfilePage } from '../components/ProfilePage'

function renderProfilePage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })

  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={['/profile']}>
        <ProfilePage />
        <CurrentPath />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

function CurrentPath() {
  const location = useLocation()

  return <output aria-label="Current path">{location.pathname}</output>
}

function installProfileHandlers(
  parcels: Array<{ id: string; name: string; crop: string; geometry: object; createdAt: string }>,
  diagnoses: unknown[],
  email = 'farmer@example.com',
) {
  server.use(
    http.get('*/api/me', () =>
      HttpResponse.json({
        id: '7c9e6679-7425-40de-944b-e07fc1f90ae7',
        email,
      }),
    ),
    http.get('*/api/parcels', () => HttpResponse.json(parcels)),
    http.get('*/api/diagnoses', () => HttpResponse.json(diagnoses)),
  )
}

afterEach(() => useAuthStore.getState().clear())

describe('ProfilePage', () => {
  it('shows account details and counts from the existing API', async () => {
    useAuthStore.getState().setToken('profile-token')
    installProfileHandlers(
      [
        { id: 'parcel-1', name: 'North field', crop: 'potato', geometry: {}, createdAt: '' },
        { id: 'parcel-2', name: 'South field', crop: 'tomato', geometry: {}, createdAt: '' },
      ],
      [{ id: 'diagnosis-1' }],
    )

    renderProfilePage()

    expect(await screen.findByRole('heading', { name: 'farmer@example.com' })).toBeInTheDocument()
    expect(screen.getByText('F')).toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Quick stats' })).toHaveTextContent('2')
    expect(screen.getByRole('region', { name: 'Quick stats' })).toHaveTextContent('1')
    expect(screen.getByText('Name and email')).toBeInTheDocument()
    expect(screen.getByText(/Name editing unavailable/)).toHaveTextContent('farmer@example.com')
  })

  it('builds avatar initials from multiple email name parts', async () => {
    useAuthStore.getState().setToken('profile-token')
    installProfileHandlers([], [], 'farmer.fields@example.com')

    renderProfilePage()

    expect(await screen.findByText('FF')).toBeInTheDocument()
  })

  it('shows an empty state when there are no fields or diagnoses', async () => {
    useAuthStore.getState().setToken('profile-token')
    installProfileHandlers([], [])

    renderProfilePage()

    expect(await screen.findByText('Add your first field')).toHaveAttribute('href', '/')
    expect(screen.getByRole('region', { name: 'Quick stats' })).toHaveTextContent('0')
  })

  it('shows a loading state while profile data is fetched', async () => {
    useAuthStore.getState().setToken('profile-token')
    server.use(
      http.get('*/api/me', async () => {
        await new Promise((resolve) => window.setTimeout(resolve, 30))
        return HttpResponse.json({
          id: '7c9e6679-7425-40de-944b-e07fc1f90ae7',
          email: 'farmer@example.com',
        })
      }),
      http.get('*/api/parcels', () => HttpResponse.json([])),
      http.get('*/api/diagnoses', () => HttpResponse.json([])),
    )

    renderProfilePage()

    expect(screen.getByText('Loading your profile...')).toBeInTheDocument()
    expect(await screen.findByText('farmer@example.com')).toBeInTheDocument()
  })

  it('shows a friendly error when profile data cannot be loaded', async () => {
    useAuthStore.getState().setToken('profile-token')
    server.use(
      http.get('*/api/me', () =>
        HttpResponse.json({
          id: '7c9e6679-7425-40de-944b-e07fc1f90ae7',
          email: 'farmer@example.com',
        }),
      ),
      http.get('*/api/parcels', () => HttpResponse.json([])),
      http.get('*/api/diagnoses', () => new HttpResponse(null, { status: 503 })),
    )

    renderProfilePage()

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'We could not load your profile right now. Please try again.',
    )
    expect(screen.queryByText(/status 503/i)).not.toBeInTheDocument()
  })

  it('retries profile requests after a temporary error', async () => {
    useAuthStore.getState().setToken('profile-token')
    let diagnosisRequests = 0

    server.use(
      http.get('*/api/me', () =>
        HttpResponse.json({
          id: '7c9e6679-7425-40de-944b-e07fc1f90ae7',
          email: 'farmer@example.com',
        }),
      ),
      http.get('*/api/parcels', () => HttpResponse.json([])),
      http.get('*/api/diagnoses', () => {
        diagnosisRequests += 1
        return diagnosisRequests === 1
          ? new HttpResponse(null, { status: 503 })
          : HttpResponse.json([])
      }),
    )

    renderProfilePage()

    fireEvent.click(await screen.findByRole('button', { name: 'Try again' }))

    expect(await screen.findByRole('heading', { name: 'farmer@example.com' })).toBeInTheDocument()
    expect(diagnosisRequests).toBe(2)
  })

  it('shows unsupported account settings and links to the example plans', async () => {
    useAuthStore.getState().setToken('profile-token')
    installProfileHandlers([], [])

    renderProfilePage()
    await screen.findByRole('heading', { name: 'farmer@example.com' })

    expect(screen.getByRole('button', { name: /Password/ })).toBeDisabled()
    expect(screen.getByText('Password changes are not available yet.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'View plans' })).toHaveAttribute('href', '/plans')
    expect(screen.getByText('View example plans, prices, and limits.')).toBeInTheDocument()

    const emailAlertsSwitch = screen.getByRole('switch', { name: 'Not available yet' })
    expect(emailAlertsSwitch).toBeDisabled()
    expect(emailAlertsSwitch).toHaveProperty('checked', false)
    expect(screen.getByText('Email alert preferences are not available yet.')).toBeInTheDocument()

    expect(screen.getByRole('button', { name: 'Delete account' })).toBeDisabled()
    expect(screen.getByText('Account deletion is not available yet.')).toBeInTheDocument()
  })

  it('clears the session and navigates to sign in when signing out', async () => {
    useAuthStore.getState().setToken('profile-token')
    installProfileHandlers([], [])

    renderProfilePage()
    await screen.findByRole('heading', { name: 'farmer@example.com' })
    fireEvent.click(screen.getByRole('button', { name: /Sign out/ }))

    await waitFor(() => {
      expect(screen.getByLabelText('Current path')).toHaveTextContent('/login')
    })
    expect(useAuthStore.getState().token).toBeNull()
  })
})
