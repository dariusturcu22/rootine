import { useId, type ReactNode } from 'react'
import { LoginMapBackdrop } from './LoginMapBackdrop'
import './LoginPage.css'

interface AuthCardProps {
  children: ReactNode
  description: string
  eyebrow: string
  footer: ReactNode
  title: string
}

export function AuthCard({ children, description, eyebrow, footer, title }: AuthCardProps) {
  const titleId = useId()

  return (
    <main className="login-page">
      <LoginMapBackdrop />
      <section aria-labelledby={titleId} className="login-card">
        <p className="eyebrow">{eyebrow}</p>
        <h1 id={titleId}>{title}</h1>
        <p className="login-description">{description}</p>
        {children}
        {footer}
      </section>
    </main>
  )
}
