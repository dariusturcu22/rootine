import { useQuery } from '@tanstack/react-query'
import { getDiagnoses, getMe } from '../../../lib/apiClient'

export const profileKeys = {
  currentUser: ['me'] as const,
  diagnoses: ['diagnoses'] as const,
}

export function useCurrentUser() {
  return useQuery({
    queryKey: profileKeys.currentUser,
    queryFn: getMe,
  })
}

export function useDiagnoses() {
  return useQuery({
    queryKey: profileKeys.diagnoses,
    queryFn: () => getDiagnoses(),
  })
}
