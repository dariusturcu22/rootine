export function getAvatarInitials(email: string): string {
  const localPart = email.split('@')[0] ?? ''
  const nameParts = localPart.split(/[._-]+/).filter(Boolean)
  const initials = nameParts
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('')

  return initials || 'U'
}
