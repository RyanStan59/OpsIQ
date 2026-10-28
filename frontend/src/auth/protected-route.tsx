import { Navigate, Outlet, useLocation } from 'react-router';
import { ErrorState, LoadingState } from '../components/ui/states';
import { useAuth } from './auth-context';

export function ProtectedRoute() {
  const auth = useAuth();
  const location = useLocation();
  if (auth.loading)
    return (
      <div className="auth-status">
        <LoadingState label="Checking your session…" />
      </div>
    );
  if (auth.error)
    return (
      <div className="auth-status">
        <ErrorState message="Could not check your session." onRetry={auth.retry} />
      </div>
    );
  if (!auth.user)
    return (
      <Navigate
        to={`/login?returnTo=${encodeURIComponent(location.pathname + location.search)}`}
        replace
      />
    );
  return <Outlet />;
}
