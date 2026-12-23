import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import { server } from '../../../test/msw/server'
import { ForgotPasswordPage } from '../components/ForgotPasswordPage'

vi.mock('../components/LoginMapBackdrop', () => ({
  LoginMapBackdrop: () => null,
}))

function renderForgotPasswordPage() {
  const queryClient = new QueryClient({
    defaultOptions: { mutations: { retry: false } },
  })

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <ForgotPasswordPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('ForgotPasswordPage', () => {
  it('shows a generic confirmation after requesting a reset', async () => {
    const user = userEvent.setup()
    renderForgotPasswordPage()

    await user.type(screen.getByLabelText('Email'), 'farmer@example.com')
    await user.click(screen.getByRole('button', { name: 'Send reset link' }))

    expect(await screen.findByRole('status')).toHaveTextContent(
      'Check your inbox. If an account exists for that address, the link is on its way.',
    )
    expect(screen.getByRole('button', { name: 'Send reset link' })).toBeInTheDocument()
  })

  it('shows a friendly message when a reset request fails', async () => {
    const user = userEvent.setup()
    server.use(
      http.post('*/api/auth/password-reset/request', () => new HttpResponse(null, { status: 500 })),
    )
    renderForgotPasswordPage()

    await user.type(screen.getByLabelText('Email'), 'farmer@example.com')
    await user.click(screen.getByRole('button', { name: 'Send reset link' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'We could not send reset instructions right now. Please try again.',
    )
  })
})
