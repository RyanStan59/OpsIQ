import { createContext, useContext } from 'react';

export interface SignedInUser {
  id: string;
  full_name: string;
}
export interface AuthState {
  user: SignedInUser | null;
  loading: boolean;
  error: Error | null;
  retry: () => void;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}
export const AuthContext = createContext<AuthState | null>(null);
export function useAuth() {
  const auth = useContext(AuthContext);
  if (!auth) throw new Error('AuthProvider is required.');
  return auth;
}
