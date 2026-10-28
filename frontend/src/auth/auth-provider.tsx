import { useEffect, useState, type ReactNode } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, apiGet, apiPost, resetCsrfToken } from '../api/client';
import { AuthContext, type SignedInUser } from './auth-context';

export function AuthProvider({ children }: { children: ReactNode }) {
  const cache = useQueryClient();
  const [clearing, setClearing] = useState(false);
  const auth = useQuery({
    queryKey: ['auth'],
    queryFn: async ({ signal }): Promise<SignedInUser | null> => {
      let user: SignedInUser | null;
      try {
        user = await apiGet<SignedInUser>('auth/me', signal);
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) user = null;
        else throw error;
      }
      const previous = cache.getQueryData<SignedInUser | null>(['auth']);
      if (previous?.id !== user?.id) {
        resetCsrfToken();
        await cache.cancelQueries({ predicate: (query) => query.queryKey[0] !== 'auth' });
        cache.removeQueries({ predicate: (query) => query.queryKey[0] !== 'auth' });
      }
      return user;
    },
    retry: false,
    staleTime: 0,
    refetchOnWindowFocus: true,
  });

  useEffect(() => {
    async function expire() {
      setClearing(true);
      resetCsrfToken();
      await cache.cancelQueries();
      cache.removeQueries({ predicate: (query) => query.queryKey[0] !== 'auth' });
      cache.setQueryData(['auth'], null);
      setClearing(false);
    }
    const handler = () => {
      void expire();
    };
    window.addEventListener('opsiq:session-expired', handler);
    return () => window.removeEventListener('opsiq:session-expired', handler);
  }, [cache]);

  // /me may report expiry after a tab regains focus without a ticket request.
  useEffect(() => {
    if (auth.data === null) {
      resetCsrfToken();
      void cache.cancelQueries({ predicate: (query) => query.queryKey[0] !== 'auth' });
      cache.removeQueries({ predicate: (query) => query.queryKey[0] !== 'auth' });
    }
  }, [auth.data, cache]);

  async function login(email: string, password: string) {
    resetCsrfToken();
    const user = await apiPost<SignedInUser, { email: string; password: string }>('auth/login', {
      email,
      password,
    });
    await cache.cancelQueries();
    cache.removeQueries({ predicate: (query) => query.queryKey[0] !== 'auth' });
    resetCsrfToken(); // Login rotated the cookie, so the old session's CSRF token is invalid.
    cache.setQueryData(['auth'], user);
  }

  async function logout() {
    try {
      await apiPost<void, Record<string, never>>('auth/logout', {});
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 401)) throw error;
    }
    window.dispatchEvent(new Event('opsiq:session-expired'));
  }

  return (
    <AuthContext.Provider
      value={{
        user: clearing ? null : (auth.data ?? null),
        loading: auth.isPending || clearing,
        error: auth.error,
        retry: () => {
          void auth.refetch();
        },
        login,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
