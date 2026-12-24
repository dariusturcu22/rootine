import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { beforeEach, describe, expect, it } from 'vitest'
import { useDemoSubscriptionStore } from '../store/demoSubscriptionStore'
import { PlansPage } from './PlansPage'

function renderPlansPage(initialPath = '/plans') {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[initialPath]}>
        <PlansPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  window.localStorage.clear()
  useDemoSubscriptionStore.getState().reset()
})

describe('PlansPage plan display', () => {
  it('shows example plans and calculates the annual discount', () => {
    renderPlansPage()

    const planCatalog = within(screen.getByRole('region', { name: 'Example plans' }))
    expect(planCatalog.getByText('0 RON', { selector: '.plans-price strong' })).toBeInTheDocument()
    expect(planCatalog.getByText('25 RON', { selector: '.plans-price strong' })).toBeInTheDocument()
    expect(planCatalog.getByText('60 RON', { selector: '.plans-price strong' })).toBeInTheDocument()
    expect(screen.getByText('6 parcels')).toBeInTheDocument()
    expect(screen.getByText('200 leaf checks a month')).toBeInTheDocument()
    expect(
      screen.getByRole('region', { name: 'Plan preview: payments are always simulated' }),
    ).toHaveTextContent('The free trial is simulated and remembered only in this browser.')

    fireEvent.click(screen.getByRole('radio', { name: 'Yearly, 25% off' }))

    expect(
      planCatalog.getByText('225 RON', { selector: '.plans-price strong' }),
    ).toBeInTheDocument()
    expect(
      planCatalog.getByText('540 RON', { selector: '.plans-price strong' }),
    ).toBeInTheDocument()
    expect(screen.getByText('18.75 RON per month, billed yearly')).toBeInTheDocument()
  })

  it('uses live parcel data and exposes mobile plan details on demand', async () => {
    renderPlansPage()

    expect(await screen.findByText('You use 2 of 6 parcels on Free.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Hide Plus details' })).toHaveAttribute(
      'aria-expanded',
      'true',
    )
    fireEvent.click(screen.getByRole('button', { name: 'Show Pro details' }))

    expect(screen.getByRole('button', { name: 'Hide Pro details' })).toHaveAttribute(
      'aria-expanded',
      'true',
    )
    expect(screen.getByRole('button', { name: 'Show Plus details' })).toHaveAttribute(
      'aria-expanded',
      'false',
    )
    expect(
      within(screen.getByRole('region', { name: 'Example plans' })).getByText('Unlimited parcels', {
        selector: '.plans-features li',
      }),
    ).toBeInTheDocument()
  })

  it('explains what is simulated and what needs backend support', () => {
    renderPlansPage()

    const prototypeNotice = screen.getByRole('region', {
      name: 'Plan preview: payments are always simulated',
    })
    expect(prototypeNotice).toHaveTextContent('Checkout, trial conversion, cancellation')
    expect(prototypeNotice).toHaveTextContent('no real payment is processed')
    expect(prototypeNotice).toHaveTextContent(
      'Expose subscription APIs and the agreed plan catalog, prices, and limits',
    )
    expect(prototypeNotice).toHaveTextContent('Store subscriptions per account')
    expect(prototypeNotice).not.toHaveTextContent('payment provider')
  })
})

describe('PlansPage subscription lifecycle', () => {
  it('simulates the free month, active, and expired states without card fields', async () => {
    renderPlansPage()
    fireEvent.click(screen.getByRole('button', { name: 'Choose Plus' }))

    const paymentDialog = within(screen.getByRole('dialog', { name: 'Plus' }))
    expect(paymentDialog.getByText('Free for 30 days')).toBeInTheDocument()
    expect(paymentDialog.getByText('Then 25 RON a month. Cancel any time.')).toBeInTheDocument()
    expect(paymentDialog.getByText('Simulation only')).toBeInTheDocument()
    expect(paymentDialog.getByText('No money moves. This is a preview.')).toBeInTheDocument()
    expect(paymentDialog.getByText('Test card •••• 4242')).toBeInTheDocument()
    expect(paymentDialog.getByText('Due today')).toBeInTheDocument()
    expect(paymentDialog.getByText('0 RON')).toBeInTheDocument()
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Start free month' }))
    expect(screen.getByText('Free month')).toBeInTheDocument()
    expect(await screen.findByText('You use 2 of 20 parcels on Plus.')).toBeInTheDocument()
    expect(screen.getByText(/You won't be charged until/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Your plan now' })).toBeDisabled()
    expect(screen.getByRole('region', { name: 'Demo subscription' })).toHaveTextContent(
      'Your subscription',
    )
    const pageChildren = Array.from(
      screen.getByRole('heading', { name: 'Grow with your farm' }).closest('.plans-page')
        ?.children ?? [],
    )
    const subscriptionIndex = pageChildren.indexOf(
      screen.getByRole('region', { name: 'Demo subscription' }),
    )
    const plansIndex = pageChildren.indexOf(screen.getByRole('region', { name: 'Example plans' }))
    expect(subscriptionIndex).toBeGreaterThan(plansIndex)

    fireEvent.click(screen.getByRole('button', { name: 'Simulate trial end' }))
    expect(screen.getByText('Active')).toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Demo subscription' })).toHaveTextContent(
      /Billed monthly\. Next billing date:/,
    )

    fireEvent.click(screen.getByRole('button', { name: 'Simulate expiry' }))
    expect(screen.getByText('Expired')).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('Your example Plus plan has expired.')
    expect(await screen.findByText('You use 2 of 6 parcels on Free.')).toBeInTheDocument()
  })

  it('cancels a paid trial at the end of the trial period', async () => {
    renderPlansPage()
    fireEvent.click(screen.getByRole('button', { name: 'Choose Plus' }))
    fireEvent.click(screen.getByRole('button', { name: 'Start free month' }))
    fireEvent.click(screen.getByRole('button', { name: 'Cancel subscription' }))

    const cancellationDialog = screen.getByRole('dialog', { name: 'Cancel subscription' })
    expect(cancellationDialog).toHaveTextContent('You can keep using Plus until')
    expect(cancellationDialog).toHaveTextContent("It won't renew after that.")

    fireEvent.click(screen.getByRole('button', { name: 'Confirm cancellation' }))
    const subscriptionSummary = screen.getByRole('region', { name: 'Demo subscription' })
    expect(subscriptionSummary).toHaveTextContent('Cancelled')
    expect(subscriptionSummary).toHaveTextContent("Your Plus plan won't renew.")
    expect(screen.getByRole('button', { name: 'Simulate period end' })).toBeInTheDocument()
    expect(await screen.findByText('You use 2 of 20 parcels on Plus.')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Simulate period end' }))
    expect(await screen.findByText('You use 2 of 6 parcels on Free.')).toBeInTheDocument()
  })

  it('shows a friendly failed-payment state while keeping the current plan', () => {
    renderPlansPage()
    fireEvent.click(screen.getByRole('button', { name: 'Choose Pro' }))
    fireEvent.click(screen.getByRole('button', { name: 'Preview failed payment' }))

    expect(window.localStorage.getItem('rootine-has-used-free-trial')).toBeNull()
    expect(screen.getByRole('alert')).toHaveTextContent(
      'The simulated payment for Pro failed. Your Free plan has not changed.',
    )
    expect(screen.getByText('Payment failed')).toBeInTheDocument()
  })

  it('starts a new subscription immediately if the free trial was already used', () => {
    const firstPage = renderPlansPage()
    fireEvent.click(screen.getByRole('button', { name: 'Choose Plus' }))
    fireEvent.click(screen.getByRole('button', { name: 'Start free month' }))
    expect(window.localStorage.getItem('rootine-has-used-free-trial')).toBe('true')
    firstPage.unmount()
    useDemoSubscriptionStore.getState().reset()

    renderPlansPage()
    fireEvent.click(screen.getByRole('button', { name: 'Choose Plus' }))

    const paymentDialog = within(screen.getByRole('dialog', { name: 'Subscribe to Plus' }))
    expect(paymentDialog.getByText('Free trial already used')).toBeInTheDocument()
    expect(
      paymentDialog.getByText('Your subscription starts today at 25 RON a month.'),
    ).toBeInTheDocument()
    expect(
      paymentDialog.getByText('25 RON', { selector: '.plans-payment-total-amount' }),
    ).toBeInTheDocument()
    expect(
      paymentDialog.queryByRole('button', { name: 'Start free month' }),
    ).not.toBeInTheDocument()

    fireEvent.click(paymentDialog.getByRole('button', { name: 'Subscribe now' }))
    expect(screen.getByText('Active')).toBeInTheDocument()
    expect(screen.queryByText('Free month')).not.toBeInTheDocument()
  })
})

describe('PlansPage billing and limits', () => {
  it('keeps the subscription billing period distinct from the price switch', () => {
    renderPlansPage()
    fireEvent.click(screen.getByRole('radio', { name: 'Yearly, 25% off' }))
    fireEvent.click(screen.getByRole('button', { name: 'Choose Plus' }))
    fireEvent.click(screen.getByRole('button', { name: 'Start free month' }))

    const subscriptionSummary = screen.getByRole('region', { name: 'Demo subscription' })
    expect(subscriptionSummary).toHaveTextContent(/You won't be charged until/)
    expect(subscriptionSummary).toHaveTextContent(/225 RON per year/)

    fireEvent.click(screen.getByRole('button', { name: 'Simulate trial end' }))
    expect(screen.getByRole('region', { name: 'Demo subscription' })).toHaveTextContent(
      /Billed yearly\. Next billing date:/,
    )

    fireEvent.click(screen.getByRole('radio', { name: 'Monthly' }))
    expect(screen.getByRole('region', { name: 'Demo subscription' })).toHaveTextContent(
      /Billed yearly\. Next billing date:/,
    )
    expect(
      within(screen.getByRole('region', { name: 'Example plans' })).getByText('25 RON', {
        selector: '.plans-price strong',
      }),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Switch to monthly billing' })).toBeEnabled()
  })

  it('confirms a billing-period change for the current paid plan', () => {
    renderPlansPage()
    fireEvent.click(screen.getByRole('button', { name: 'Choose Plus' }))
    fireEvent.click(screen.getByRole('button', { name: 'Start free month' }))
    fireEvent.click(screen.getByRole('radio', { name: 'Yearly, 25% off' }))
    fireEvent.click(screen.getByRole('button', { name: 'Switch to yearly billing' }))

    expect(screen.getByRole('dialog', { name: 'Change billing period' })).toHaveTextContent(
      'Switch Plus to yearly billing at 225 RON per year?',
    )
    expect(screen.getByRole('dialog', { name: 'Change billing period' })).toHaveTextContent(
      'no payment or backend update occurs',
    )

    fireEvent.click(screen.getByRole('button', { name: 'Confirm yearly billing' }))
    const subscriptionSummary = screen.getByRole('region', { name: 'Demo subscription' })
    expect(subscriptionSummary).toHaveTextContent(/You won't be charged until/)
    expect(subscriptionSummary).toHaveTextContent(/225 RON per year/)
  })

  it('shows a simple upgrade prompt when the parcel limit is reached', () => {
    renderPlansPage('/plans?limit=parcels')

    const parcelLimitAlert = within(screen.getByRole('alert'))
    expect(parcelLimitAlert.getByText('Parcel limit reached')).toBeInTheDocument()
    expect(parcelLimitAlert.getByText('Upgrade your plan to add more parcels.')).toBeInTheDocument()
    expect(parcelLimitAlert.queryByText('Plus')).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Compare example plans' })).not.toBeInTheDocument()
  })
})
