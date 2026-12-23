import type { FormEventHandler } from 'react'
import { Button, TextField } from '../../../components'
import { LoginPasswordInput } from './LoginPasswordInput'
import { PasswordStrength } from './PasswordStrength'

interface RegisterFormProps {
  confirmPassword: string
  email: string
  error: string | null
  isSubmitting: boolean
  onConfirmPasswordChange: (value: string) => void
  onEmailChange: (value: string) => void
  onPasswordChange: (value: string) => void
  onSubmit: FormEventHandler<HTMLFormElement>
  password: string
}

export function RegisterForm({
  confirmPassword,
  email,
  error,
  isSubmitting,
  onConfirmPasswordChange,
  onEmailChange,
  onPasswordChange,
  onSubmit,
  password,
}: RegisterFormProps) {
  return (
    <form className="login-form" onSubmit={onSubmit}>
      <TextField
        autoComplete="email"
        id="register-email"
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
          autoComplete="new-password"
          id="register-password"
          name="password"
          onChange={onPasswordChange}
          placeholder="At least 8 characters"
          value={password}
        />
      </label>
      {password.length > 0 && <PasswordStrength password={password} />}
      <label>
        Confirm password
        <LoginPasswordInput
          autoComplete="new-password"
          id="confirm-password"
          name="confirmPassword"
          onChange={onConfirmPasswordChange}
          placeholder="Type it again"
          value={confirmPassword}
        />
      </label>
      {error && (
        <p className="login-error" role="alert">
          {error}
        </p>
      )}
      <Button disabled={isSubmitting} type="submit">
        {isSubmitting ? 'Creating account...' : 'Create account'}
      </Button>
    </form>
  )
}
