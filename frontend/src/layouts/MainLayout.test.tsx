import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useDemoSubscriptionStore } from '../features/subscription/store/demoSubscriptionStore'
import { MainLayout } from './MainLayout'

const alertStreamState = vi.hoisted(() => ({
  receivedCount: 0,
  alerts: [] as Array<{ generatedAt: string }>,
}))

vi.mock('../features/alerts/hooks/useAlertStream', () => ({
  AlertStreamProvider: ({ children }: { children: import('react').ReactNode }) => children,
  useAlertStream: () => alertStreamState,
}))

function renderLayout(initialPath = '/') {
  const queryClient = new QueryClient()

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[initialPath]}>
        <MainLayout />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('MainLayout navigation', () => {
  beforeEach(() => {
    alertStreamState.receivedCount = 0
    alertStreamState.alerts = []
    useDemoSubscriptionStore.getState().reset()
  })

  it('shows desktop navigation and the profile plan chip', async () => {
    renderLayout('/alerts')

    const desktopNavigation = screen.getByRole('navigation', { name: 'Main navigation' })

    expect(within(desktopNavigation).getByRole('link', { name: 'Map' })).toHaveAttribute(
      'href',
      '/',
    )
    expect(within(desktopNavigation).queryByRole('link', { name: 'Risk' })).not.toBeInTheDocument()
    expect(within(desktopNavigation).getByRole('link', { name: 'Diagnose' })).toHaveAttribute(
      'href',
      '/diagnosis',
    )
    expect(within(desktopNavigation).getByRole('link', { name: 'Alerts' })).toHaveAttribute(
      'aria-current',
      'page',
    )
    expect(screen.getByRole('link', { name: /Profile.*Current plan: Free/ })).toHaveAttribute(
      'href',
      '/profile',
    )
    expect(screen.getByText('Free plan')).toBeInTheDocument()
    expect(await screen.findByText('farmer@example.com')).toBeInTheDocument()
  })

  it('shows the current paid plan in the profile chip', () => {
    useDemoSubscriptionStore.getState().setSubscription({
      nextBillingAt: '2027-01-01T00:00:00Z',
      period: 'monthly',
      planId: 'plus',
      state: 'active',
    })
    renderLayout()

    expect(screen.getByRole('link', { name: /Current plan: Plus/ })).toHaveTextContent('Plus plan')
    act(() => {
      useDemoSubscriptionStore.getState().setSubscription({
        nextBillingAt: '2027-01-01T00:00:00Z',
        period: 'monthly',
        planId: 'plus',
        state: 'expired',
      })
    })
    expect(screen.getByText('Free plan')).toBeInTheDocument()
  })

  it('shows the Rootine logo and account initials in the mobile header', async () => {
    renderLayout()

    const mobileHeader = screen.getByRole('banner')

    expect(within(mobileHeader).getByRole('link', { name: 'Rootine home' })).toHaveAttribute(
      'href',
      '/',
    )
    const accountLink = await within(mobileHeader).findByRole('link', {
      name: 'Open profile for farmer@example.com',
    })
    expect(within(accountLink).getByText('F')).toBeInTheDocument()
  })

  it('uses the full map layout only on the map route', () => {
    renderLayout()

    expect(screen.getByRole('main')).toHaveClass('app-main-map')
    fireEvent.click(
      within(screen.getByRole('navigation', { name: 'Main navigation' })).getByRole('link', {
        name: 'Diagnose',
      }),
    )
    expect(screen.getByRole('main')).not.toHaveClass('app-main-map')
  })

  it('shows four mobile destinations and reserves an empty alerts badge slot', () => {
    renderLayout('/alerts')

    const mobileNavigation = screen.getByRole('navigation', {
      name: 'Mobile navigation',
      hidden: true,
    })
    const mobileLinks = within(mobileNavigation)

    expect(mobileLinks.getAllByRole('link', { hidden: true })).toHaveLength(4)
    expect(mobileLinks.getByRole('link', { name: 'Map', hidden: true })).toHaveAttribute(
      'href',
      '/',
    )
    expect(mobileLinks.getByRole('link', { name: 'Diagnose', hidden: true })).toHaveAttribute(
      'href',
      '/diagnosis',
    )

    const alertsLink = mobileLinks.getByRole('link', { name: 'Alerts', hidden: true })
    const badgeSlot = alertsLink.querySelector('.nav-badge-slot')
    expect(badgeSlot).not.toBeNull()
    expect(badgeSlot?.childNodes).toHaveLength(0)

    expect(mobileLinks.getByRole('link', { name: 'Profile', hidden: true })).toHaveAttribute(
      'href',
      '/profile',
    )
    expect(mobileLinks.queryByRole('link', { name: 'Risk', hidden: true })).not.toBeInTheDocument()
  })

  it('keeps Profile selected while viewing plans', () => {
    renderLayout('/plans')

    const mobileNavigation = screen.getByRole('navigation', {
      name: 'Mobile navigation',
      hidden: true,
    })
    expect(
      within(mobileNavigation).getByRole('link', { name: 'Profile', hidden: true }),
    ).toHaveClass('nav-link-active')
    expect(screen.getByRole('link', { name: /Profile: .*Current plan: Free/ })).toHaveClass(
      'sidebar-profile-chip-active',
    )
  })

  it('shows unread counts in both navs and clears them when Alerts is visited', async () => {
    alertStreamState.receivedCount = 2
    renderLayout()

    const desktopNavigation = screen.getByRole('navigation', { name: 'Main navigation' })
    const mobileNavigation = screen.getByRole('navigation', {
      name: 'Mobile navigation',
      hidden: true,
    })
    const alertLinkName = 'Alerts, 2 unread notifications'

    expect(
      await within(desktopNavigation).findByRole('link', { name: alertLinkName }),
    ).toBeInTheDocument()
    expect(
      await within(mobileNavigation).findByRole('link', {
        name: alertLinkName,
        hidden: true,
      }),
    ).toBeInTheDocument()
    expect(await screen.findAllByText('2')).toHaveLength(2)
    expect(within(desktopNavigation).getByText('2')).toHaveClass('nav-badge-visible')

    fireEvent.click(
      within(desktopNavigation).getByRole('link', {
        name: alertLinkName,
      }),
    )

    const alertsLink = within(desktopNavigation).getByRole('link', { name: 'Alerts' })
    expect(alertsLink.querySelector('.nav-badge-slot')).toBeEmptyDOMElement()

    fireEvent.click(within(desktopNavigation).getByRole('link', { name: 'Map' }))

    const alertsLinkAfterLeaving = within(desktopNavigation).getByRole('link', { name: 'Alerts' })
    expect(alertsLinkAfterLeaving.querySelector('.nav-badge-slot')).toBeEmptyDOMElement()
  })
})
