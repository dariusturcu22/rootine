import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { useParcelRisks } from '../api/hooks'
import { RiskParcelCard } from './RiskDetails'

function RiskCardFixture({ parcelId }: { parcelId: string }) {
  const [query] = useParcelRisks([parcelId])
  return <RiskParcelCard query={query} />
}

function renderRiskCard(parcelId: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })

  return render(
    <QueryClientProvider client={queryClient}>
      <RiskCardFixture parcelId={parcelId} />
    </QueryClientProvider>,
  )
}

describe('RiskParcelCard', () => {
  it('shows the live risk assessment and disease details', async () => {
    renderRiskCard('3b241101-e2bb-4255-8caf-4136c566a962')

    expect(await screen.findByText('42/100')).toBeInTheDocument()
    expect(
      screen.getByText(
        'Mock response: fixed medium risk, real weather rules are not implemented yet.',
      ),
    ).toBeInTheDocument()
    expect(screen.getByText('late blight')).toBeInTheDocument()
    expect(screen.getByText('hutton model')).toBeInTheDocument()
    expect(screen.getByRole('progressbar', { name: 'Risk index' })).toHaveAttribute(
      'aria-valuenow',
      '42',
    )
  })

  it('explains when a crop has no weather model without showing a risk index', async () => {
    renderRiskCard('7c9e6679-7425-40de-944b-e07fc1f90ae7')

    expect(
      await screen.findByText('No weather model is available for this crop.'),
    ).toBeInTheDocument()
    expect(screen.queryByRole('progressbar', { name: 'Risk index' })).not.toBeInTheDocument()
  })
})
