import { useQueries } from '@tanstack/react-query'
import { getParcelRisk } from '../../../lib/apiClient'

export function useParcelRisks(parcelIds: string[]) {
  return useQueries({
    queries: parcelIds.map((id) => ({
      queryKey: ['parcels', id, 'risk'],
      queryFn: () => getParcelRisk(id),
      retry: false,
    })),
  })
}
