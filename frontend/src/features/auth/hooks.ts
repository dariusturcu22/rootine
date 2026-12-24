import { useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router'
import { useDemoSubscriptionStore } from '../subscription/store/demoSubscriptionStore'
import { useAuthStore } from './store/authStore'

export function useSignOut() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const clearToken = useAuthStore((state) => state.clear)

  return () => {
    queryClient.clear()
    clearToken()
    useDemoSubscriptionStore.getState().reset()
    navigate('/login', { replace: true })
  }
}
