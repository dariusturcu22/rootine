import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useAuthStore } from './features/auth/store/authStore'
import { useDemoSubscriptionStore } from './features/subscription/store/demoSubscriptionStore'
import { SESSION_EXPIRED_EVENT } from './lib/apiClient'
import App from './App'

vi.mock('./features/maps/components/MapView', () => ({
  MapView: () => <section aria-label="Map of Romania" />,
}))

vi.mock('./features/profile/components/ProfilePage', () => ({
  ProfilePage: () => <section aria-label="Profile page" />,
}))

vi.mock('./features/weather/components/RiskView', () => ({
  RiskView: () => <section aria-label="Risk page" />,
}))

vi.mock('./features/alerts/hooks/useAlertStream', () => ({
  AlertStreamProvider: ({ children }: { children: import('react').ReactNode }) => children,
  useAlertStream: () => ({
    status: 'connecting',
    alerts: [],
    errorMessage: null,
    receivedCount: 0,
  }),
}))

describe('App', () => {
  afterEach(() => {
    useAuthStore.getState().clear()
    useDemoSubscriptionStore.getState().reset()
  })

  function renderApp(initialPath = '/', queryClient = new QueryClient()) {
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={[initialPath]}>
          <App />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    return queryClient
  }

  it('starts unauthenticated visitors on the login page', () => {
    renderApp()

    expect(screen.getByRole('heading', { name: 'Sign in to Rootine' })).toBeInTheDocument()
    expect(screen.queryByLabelText('Map of Romania')).not.toBeInTheDocument()
  })

  it('renders the public forgot-password route', () => {
    renderApp('/forgot-password')

    expect(screen.getByRole('heading', { name: 'Reset your password' })).toBeInTheDocument()
    expect(screen.getByLabelText('Email')).toBeInTheDocument()
  })

  it('renders the public reset-password route with a URL token', () => {
    renderApp('/reset-password?token=single-use-token')

    expect(screen.getByRole('heading', { name: 'Choose a new password' })).toBeInTheDocument()
    expect(screen.getByLabelText('New password')).toBeInTheDocument()
  })

  it('renders the component gallery on its development-only route', () => {
    renderApp('/dev/components')

    expect(screen.getByRole('heading', { name: 'Shared components' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Inputs' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Dropdown' })).toBeInTheDocument()
  })

  it('redirects protected deep links to login when unauthenticated', () => {
    renderApp('/risk')

    expect(screen.getByRole('heading', { name: 'Sign in to Rootine' })).toBeInTheDocument()
  })

  it('keeps the risk page reachable directly', () => {
    useAuthStore.getState().setToken('valid-access-token')
    renderApp('/risk')

    expect(screen.getByLabelText('Risk page')).toBeInTheDocument()
  })

  it('renders the layout after a token is present', () => {
    useAuthStore.getState().setToken('valid-access-token')
    renderApp()

    expect(screen.getAllByText('Rootine')).toHaveLength(2)
    expect(screen.getByLabelText('Map of Romania')).toBeInTheDocument()
  })

  it('renders the profile route for authenticated users', () => {
    useAuthStore.getState().setToken('valid-access-token')
    renderApp('/profile')

    expect(screen.getByLabelText('Profile page')).toBeInTheDocument()
  })

  it('protects the profile route for unauthenticated visitors', () => {
    renderApp('/profile')

    expect(screen.getByRole('heading', { name: 'Sign in to Rootine' })).toBeInTheDocument()
  })

  it('renders the plans route for authenticated users', () => {
    useAuthStore.getState().setToken('valid-access-token')
    renderApp('/plans')

    expect(screen.getByRole('heading', { name: 'Grow with your farm' })).toBeInTheDocument()
  })

  it('protects the plans route for unauthenticated visitors', () => {
    renderApp('/plans')

    expect(screen.getByRole('heading', { name: 'Sign in to Rootine' })).toBeInTheDocument()
  })

  it('opens the profile page from the main navigation', () => {
    useAuthStore.getState().setToken('valid-access-token')
    renderApp()

    fireEvent.click(screen.getByRole('link', { name: /Profile: .*Current plan: Free/ }))

    expect(screen.getByLabelText('Profile page')).toBeInTheDocument()
  })

  it('clears the token and returns to login when signing out', async () => {
    useAuthStore.getState().setToken('valid-access-token')
    const queryClient = new QueryClient()
    queryClient.setQueryData(['parcels'], [{ id: 'user-a-parcel' }])
    renderApp('/', queryClient)

    fireEvent.click(screen.getByRole('button', { name: 'Sign out' }))

    expect(await screen.findByRole('heading', { name: 'Sign in to Rootine' })).toBeInTheDocument()
    expect(useAuthStore.getState().token).toBeNull()
    expect(queryClient.getQueryData(['parcels'])).toBeUndefined()
  })

  it('redirects to login when the session expires', async () => {
    useAuthStore.getState().setToken('expired-access-token')
    renderApp()

    window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))

    expect(await screen.findByRole('heading', { name: 'Sign in to Rootine' })).toBeInTheDocument()
  })
})
