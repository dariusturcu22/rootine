import type { FormEventHandler } from 'react'
import { Link } from 'react-router'
import { Button, TextField } from '../../../components'
import { LoginPasswordInput } from './LoginPasswordInput'

interface SignInFormProps {
  email: string
  error: string | null
  isSubmitting: boolean
  keepSignedIn: boolean
  onEmailChange: (value: string) => void
  onKeepSignedInChange: (value: boolean) => void
  onPasswordChange: (value: string) => void
  onSubmit: FormEventHandler<HTMLFormElement>
  password: string
  success: string | null
}

export function SignInForm({
  email,
  error,
  isSubmitting,
  keepSignedIn,
  onEmailChange,
  onKeepSignedInChange,
  onPasswordChange,
  onSubmit,
  password,
  success,
}: SignInFormProps) {
  return (
    <form className="login-form" onSubmit={onSubmit}>
      <TextField
        autoComplete="email"
        id="login-email"
        label="Email"
        name="email"
        onChange={(event) => onEmailChange(event.currentTarget.value)}
        placeholder="you@example.com"
        required
        type="email"
        value={email}
      />
      <label>
        Password
        <LoginPasswordInput
          autoComplete="current-password"
          id="login-password"
          name="password"
          onChange={onPasswordChange}
          placeholder="Your password"
          value={password}
        />
      </label>
      <div className="login-options">
        <label className="login-remember">
          <input
            checked={keepSignedIn}
            disabled={isSubmitting}
            onChange={(event) => onKeepSignedInChange(event.currentTarget.checked)}
            type="checkbox"
          />
          <span>Keep me signed in</span>
        </label>
        <Link className="login-forgot-password" to="/forgot-password">
          Forgot password?
        </Link>
      </div>
      {error && (
        <p className="login-error" role="alert">
          {error}
        </p>
      )}
      {success && (
        <p className="login-success" role="status">
          {success}
        </p>
      )}
      <Button disabled={isSubmitting} type="submit">
        {isSubmitting ? 'Signing in...' : 'Sign in'}
      </Button>
    </form>
  )
}
