import { useMutation, useQueryClient } from '@tanstack/react-query'
import { confirmPasswordReset, requestPasswordReset } from '../../../lib/apiClient'
import { useAuthStore } from '../store/authStore'

export function useRequestPasswordReset() {
  return useMutation({
    mutationFn: ({ email }: { email: string }) => requestPasswordReset(email),
  })
}

export function useConfirmPasswordReset() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ token, newPassword }: { token: string; newPassword: string }) =>
      confirmPasswordReset(token, newPassword),
    onSuccess: () => {
      queryClient.clear()
      useAuthStore.getState().clear()
    },
  })
}
