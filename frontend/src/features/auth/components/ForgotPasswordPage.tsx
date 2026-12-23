import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { Button, TextField } from '../../../components'
import { useRequestPasswordReset } from '../api/hooks'
import { AuthCard } from './AuthCard'

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const requestMutation = useRequestPasswordReset()

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    requestMutation.mutate({ email })
  }

  return (
    <AuthCard
      description="Enter your email and we'll send a reset link if an account exists."
      eyebrow="ACCOUNT HELP"
      footer={
        <p className="login-mode-switch">
          <Link to="/login">Back to sign in</Link>
        </p>
      }
      title="Reset your password"
    >
      <form className="login-form" onSubmit={handleSubmit}>
        <TextField
          autoComplete="email"
          id="forgot-password-email"
          label="Email"
          name="email"
          onChange={(event) => {
            setEmail(event.currentTarget.value)
            requestMutation.reset()
          }}
          placeholder="you@example.com"
          required
          type="email"
          value={email}
        />
        {requestMutation.isError && (
          <p className="login-error" role="alert">
            We could not send reset instructions right now. Please try again.
          </p>
        )}
        <Button disabled={requestMutation.isPending} type="submit">
          {requestMutation.isPending ? 'Sending...' : 'Send reset link'}
        </Button>
        {requestMutation.isSuccess && (
          <p className="login-success" role="status">
            <strong>Check your inbox.</strong> If an account exists for that address, the link is on
            its way.
          </p>
        )}
      </form>
    </AuthCard>
  )
}
