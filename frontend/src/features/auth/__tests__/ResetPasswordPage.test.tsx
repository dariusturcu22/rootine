import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import { useAuthStore } from '../store/authStore'
import { server } from '../../../test/msw/server'
import { ResetPasswordPage } from '../components/ResetPasswordPage'

vi.mock('../components/LoginMapBackdrop', () => ({
  LoginMapBackdrop: () => null,
}))

function renderResetPasswordPage(path = '/reset-password?token=single-use-token') {
  const queryClient = new QueryClient({
    defaultOptions: { mutations: { retry: false } },
  })

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>
        <ResetPasswordPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('ResetPasswordPage', () => {
  it('submits the URL token and new password', async () => {
    const user = userEvent.setup()
    let requestBody: unknown
    server.use(
      http.post('*/api/auth/password-reset/confirm', async ({ request }) => {
        requestBody = await request.json()
        return new HttpResponse(null, { status: 204 })
      }),
    )
    useAuthStore.getState().setToken('active-token')
    renderResetPasswordPage()

    await user.type(screen.getByLabelText('New password'), 'Password123!')
    await user.type(screen.getByLabelText('Repeat password'), 'Password123!')
    await user.click(screen.getByRole('button', { name: 'Save password' }))

    expect(await screen.findByRole('status')).toHaveTextContent(
      'Your password has been changed. Sign in with your new password.',
    )
    expect(requestBody).toEqual({
      token: 'single-use-token',
      newPassword: 'Password123!',
    })
    expect(useAuthStore.getState().token).toBeNull()
  })

  it('shows a clear generic message for a rejected reset token', async () => {
    const user = userEvent.setup()
    server.use(
      http.post('*/api/auth/password-reset/confirm', () =>
        HttpResponse.json(
          { type: 'about:blank', title: 'Bad Request', status: 400, detail: 'Invalid token.' },
          { status: 400, headers: { 'Content-Type': 'application/problem+json' } },
        ),
      ),
    )
    renderResetPasswordPage()

    await user.type(screen.getByLabelText('New password'), 'Password123!')
    await user.type(screen.getByLabelText('Repeat password'), 'Password123!')
    await user.click(screen.getByRole('button', { name: 'Save password' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'This password reset link is invalid, expired, or has already been used.',
    )
  })

  it('shows an invalid-link message when the URL has no token', () => {
    renderResetPasswordPage('/reset-password')

    expect(screen.getByRole('alert')).toHaveTextContent(
      'This password reset link is invalid, expired, or has already been used.',
    )
    expect(screen.queryByLabelText('New password')).not.toBeInTheDocument()
  })

  it('rejects mismatched passwords before contacting the backend', async () => {
    const user = userEvent.setup()
    renderResetPasswordPage()

    await user.type(screen.getByLabelText('New password'), 'Password123!')
    await user.type(screen.getByLabelText('Repeat password'), 'different-password')
    await user.click(screen.getByRole('button', { name: 'Save password' }))

    expect(screen.getByRole('alert')).toHaveTextContent('Passwords do not match.')
  })
})
