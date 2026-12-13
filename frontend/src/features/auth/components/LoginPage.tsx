import { useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useLocation, useNavigate } from 'react-router'
import { ApiError, login, register, type LoginRequest } from '../../../lib/apiClient'
import { useAuthStore } from '../store/authStore'
import { AuthCard } from './AuthCard'
import { getPasswordStrength, PASSWORD_MIN_LENGTH } from './passwordStrengthUtils'
import { RegisterForm } from './RegisterForm'
import { SignInForm } from './SignInForm'

export function LoginPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const queryClient = useQueryClient()
  const setToken = useAuthStore((state) => state.setToken)
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [keepSignedIn, setKeepSignedIn] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setSuccess(null)

    if (mode === 'register' && password !== confirmPassword) {
      setError('Passwords do not match.')
      return
    }

    if (mode === 'register' && password.length < PASSWORD_MIN_LENGTH) {
      setError(`Use at least ${PASSWORD_MIN_LENGTH} characters for your password.`)
      return
    }

    if (mode === 'register' && getPasswordStrength(password).level === 'weak') {
      setError('Choose a medium or strong password to continue.')
      return
    }

    setIsSubmitting(true)
    const credentials: LoginRequest = { email, password }

    try {
      if (mode === 'register') {
        await register(credentials)
        setPassword('')
        setConfirmPassword('')
        setMode('login')
        setSuccess('Your account is ready. Sign in with your new credentials.')
        return
      }

      const response = await login(credentials)
      queryClient.clear()
      setToken(response.accessToken, keepSignedIn)
      navigate('/', { replace: true })
    } catch (authError) {
      setError(getAuthErrorMessage(authError, mode))
    } finally {
      setIsSubmitting(false)
    }
  }

  function switchMode() {
    setMode(mode === 'login' ? 'register' : 'login')
    setPassword('')
    setConfirmPassword('')
    setError(null)
    setSuccess(null)
  }

  return (
    <AuthCard
      description={
        mode === 'login' && location.state?.sessionExpired
          ? 'Your session expired. Sign in to continue.'
          : mode === 'login'
            ? 'Sign in to continue.'
            : 'Create an account to manage your fields and crop health.'
      }
      eyebrow={mode === 'login' ? 'WELCOME BACK' : 'JOIN ROOTINE'}
      footer={
        <p className="login-mode-switch">
          {mode === 'login' ? 'New to Rootine?' : 'Already have an account?'}{' '}
          <button disabled={isSubmitting} onClick={switchMode} type="button">
            {mode === 'login' ? 'Create an account' : 'Sign in'}
          </button>
        </p>
      }
      title={mode === 'login' ? 'Sign in to Rootine' : 'Create your account'}
    >
      {mode === 'login' ? (
        <SignInForm
          email={email}
          error={error}
          isSubmitting={isSubmitting}
          keepSignedIn={keepSignedIn}
          onEmailChange={setEmail}
          onKeepSignedInChange={setKeepSignedIn}
          onPasswordChange={(value) => {
            setPassword(value)
            setError(null)
          }}
          onSubmit={handleSubmit}
          password={password}
          success={success}
        />
      ) : (
        <RegisterForm
          confirmPassword={confirmPassword}
          email={email}
          error={error}
          isSubmitting={isSubmitting}
          onConfirmPasswordChange={(value) => {
            setConfirmPassword(value)
            setError(null)
          }}
          onEmailChange={setEmail}
          onPasswordChange={(value) => {
            setPassword(value)
            setError(null)
          }}
          onSubmit={handleSubmit}
          password={password}
        />
      )}
    </AuthCard>
  )
}

function getAuthErrorMessage(error: unknown, mode: 'login' | 'register'): string {
  if (error instanceof ApiError) {
    if (mode === 'register' && error.status === 409) {
      return 'An account with this email already exists. Sign in or use a different email.'
    }
    if (mode === 'login' && error.status === 401) {
      return 'The email or password is incorrect. Check your details and try again.'
    }
    if (error.status === 422) {
      return `Enter a valid email address and a password with at least ${PASSWORD_MIN_LENGTH} characters.`
    }
  }

  return mode === 'login'
    ? 'We could not sign you in right now. Please try again.'
    : 'We could not create your account right now. Please try again.'
}
