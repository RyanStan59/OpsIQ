import { useQuery } from '@tanstack/react-query';
import { apiGet } from '../api/client';
import type { HealthResponse } from '../types/api';

export function useHealth() {
  return useQuery({
    queryKey: ['health'],
    queryFn: async ({ signal }) => {
      const health = await apiGet<HealthResponse>('health', signal);
      if (health.status !== 'ok' || health.service !== 'opsiq-api') {
        throw new Error('Unexpected health response.');
      }
      return health;
    },
    refetchInterval: 30_000,
    retry: false,
  });
}
