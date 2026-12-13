import { getPasswordStrength, PASSWORD_MIN_LENGTH } from './passwordStrengthUtils'

const PASSWORD_STRENGTH_MAX = 3

interface PasswordStrengthProps {
  password: string
}

export function PasswordStrength({ password }: PasswordStrengthProps) {
  const strength = getPasswordStrength(password)

  return (
    <div className="password-strength" data-strength={strength.level}>
      <div className="password-strength-heading">
        <span>Password strength</span>
        <span>{strength.label}</span>
      </div>
      <div
        aria-label="Password strength"
        aria-valuemax={PASSWORD_STRENGTH_MAX}
        aria-valuemin={0}
        aria-valuenow={strength.score}
        aria-valuetext={strength.label}
        className="password-strength-track"
        role="progressbar"
      >
        <span className="password-strength-fill" />
      </div>
      <p className="password-strength-hint">
        {password.length < PASSWORD_MIN_LENGTH
          ? `Use at least ${PASSWORD_MIN_LENGTH} characters.`
          : 'A mix of character types makes passwords harder to guess.'}
      </p>
    </div>
  )
}
