export const PASSWORD_MIN_LENGTH = 8
const LONG_PASSWORD_LENGTH = 12

interface PasswordStrengthResult {
  level: 'empty' | 'weak' | 'medium' | 'strong'
  score: number
  label: string
}

export function getPasswordStrength(passwordValue: string): PasswordStrengthResult {
  if (!passwordValue) {
    return { level: 'empty', score: 0, label: 'Not entered' }
  }

  const criteriaScore = [
    passwordValue.length >= PASSWORD_MIN_LENGTH,
    passwordValue.length >= LONG_PASSWORD_LENGTH,
    /[a-z]/.test(passwordValue) && /[A-Z]/.test(passwordValue),
    /\d/.test(passwordValue),
    /[^A-Za-z0-9]/.test(passwordValue),
  ].filter(Boolean).length

  if (passwordValue.length < PASSWORD_MIN_LENGTH || criteriaScore <= 2) {
    return { level: 'weak', score: 1, label: 'Weak' }
  }
  if (criteriaScore === 3) {
    return { level: 'medium', score: 2, label: 'Medium' }
  }
  return { level: 'strong', score: 3, label: 'Strong' }
}
