import { useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router'
import { Button } from '../../../components'
import { ApiError } from '../../../lib/apiClient'
import { useConfirmPasswordReset } from '../api/hooks'
import { AuthCard } from './AuthCard'
import { LoginPasswordInput } from './LoginPasswordInput'
import { PasswordStrength } from './PasswordStrength'
import { PASSWORD_MIN_LENGTH } from './passwordStrengthUtils'

const INVALID_LINK_MESSAGE =
  'This password reset link is invalid, expired, or has already been used. Request a new link to continue.'

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams()
  const token = searchParams.get('token')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const resetMutation = useConfirmPasswordReset()

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    if (password !== confirmPassword) {
      setError('Passwords do not match.')
      return
    }
    if (password.length < PASSWORD_MIN_LENGTH) {
      setError(`Use at least ${PASSWORD_MIN_LENGTH} characters for your password.`)
      return
    }
    if (token) {
      resetMutation.mutate({ token, newPassword: password })
    }
  }

  const linkError =
    resetMutation.error instanceof ApiError && resetMutation.error.status === 400
      ? INVALID_LINK_MESSAGE
      : null

  return (
    <AuthCard
      description="Your other active sessions will be signed out after the password changes."
      eyebrow="ACCOUNT HELP"
      footer={
        <p className="login-mode-switch">
          <Link to="/login">Back to sign in</Link>
        </p>
      }
      title="Choose a new password"
    >
      {!token || linkError ? (
        <p className="login-error" role="alert">
          {linkError ?? INVALID_LINK_MESSAGE} <Link to="/forgot-password">Request a new link</Link>
        </p>
      ) : resetMutation.isSuccess ? (
        <p className="login-success" role="status">
          Your password has been changed. Sign in with your new password.
        </p>
      ) : (
        <form className="login-form" onSubmit={handleSubmit}>
          <label>
            New password
            <LoginPasswordInput
              autoComplete="new-password"
              id="reset-password"
              name="password"
              onChange={(value) => {
                setPassword(value)
                setError(null)
                resetMutation.reset()
              }}
              placeholder="At least 8 characters"
              value={password}
            />
          </label>
          {password.length > 0 && <PasswordStrength compact password={password} />}
          <label>
            Repeat password
            <LoginPasswordInput
              autoComplete="new-password"
              id="reset-password-confirm"
              name="confirmPassword"
              onChange={(value) => {
                setConfirmPassword(value)
                setError(null)
                resetMutation.reset()
              }}
              placeholder="Type it again"
              value={confirmPassword}
            />
          </label>
          {error && (
            <p className="login-error" role="alert">
              {error}
            </p>
          )}
          {resetMutation.isError && (
            <p className="login-error" role="alert">
              {getSubmissionError(resetMutation.error)}
            </p>
          )}
          <Button disabled={resetMutation.isPending} type="submit">
            {resetMutation.isPending ? 'Saving...' : 'Save password'}
          </Button>
        </form>
      )}
    </AuthCard>
  )
}

function getSubmissionError(error: Error | null): string {
  if (error instanceof ApiError && error.status === 422) {
    return `Use at least ${PASSWORD_MIN_LENGTH} characters for your password.`
  }
  return 'We could not change your password right now. Please try again.'
}
