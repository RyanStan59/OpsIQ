import { useEffect, useState, type FormEvent } from 'react';
import { ChartNoAxesColumnIncreasing, Eye, EyeOff } from 'lucide-react';
import { Navigate, useSearchParams } from 'react-router';
import { useAuth } from '../auth/auth-context';
import { safeReturnTo } from '../auth/return-to';
import { ApiError } from '../api/client';
import { ErrorState, LoadingState } from '../components/ui/states';

export function LoginPage() {
  const auth = useAuth();
  const [params] = useSearchParams();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [visible, setVisible] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    document.title = 'Sign in · OpsIQ';
  }, []);
  if (auth.user && !auth.loading && !auth.error)
    return <Navigate to={safeReturnTo(params.get('returnTo'))} replace />;

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setError('');
    try {
      await auth.login(email, password);
    } catch (failure) {
      setError(
        failure instanceof ApiError && failure.status === 401
          ? 'Email or password is incorrect.'
          : failure instanceof ApiError && failure.status === 429
            ? 'Too many attempts. Please try again later.'
            : failure instanceof ApiError && failure.status === 403
              ? 'Session changed. Please try signing in again.'
              : 'Sign-in service is unavailable. Please try again.',
      );
    } finally {
      setBusy(false);
      setPassword('');
    }
  }

  return (
    <main className="login-page">
      <section className="login-card" aria-labelledby="login-heading">
        <div className="login-brand">
          <span className="brand-mark">
            <ChartNoAxesColumnIncreasing size={26} />
          </span>
          <strong>OpsIQ</strong>
        </div>
        <p className="login-workspace">Northstar Technology Services</p>
        <h1 id="login-heading">Sign in to OpsIQ</h1>
        <p className="login-intro">Your operations workspace.</p>
        {auth.loading ? (
          <LoadingState label="Checking your session…" />
        ) : auth.error ? (
          <ErrorState message="Could not check your session." onRetry={auth.retry} />
        ) : (
          <form
            onSubmit={(event) => {
              void submit(event);
            }}
            className="login-form"
          >
            <div className="ticket-field">
              <label htmlFor="login-email">Work email</label>
              <input
                id="login-email"
                name="email"
                type="email"
                autoComplete="username"
                required
                maxLength={320}
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                disabled={busy}
              />
            </div>
            <div className="ticket-field">
              <label htmlFor="login-password">Password</label>
              <div className="password-field">
                <input
                  id="login-password"
                  name="password"
                  type={visible ? 'text' : 'password'}
                  autoComplete="current-password"
                  required
                  maxLength={128}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  disabled={busy}
                />
                <button
                  type="button"
                  className="icon-button"
                  aria-label={visible ? 'Hide password' : 'Show password'}
                  aria-pressed={visible}
                  onClick={() => setVisible(!visible)}
                  disabled={busy}
                >
                  {visible ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
            </div>
            {error && <ErrorState message={error} />}
            <button className="primary-button login-submit" disabled={busy}>
              {busy ? 'Signing in…' : 'Sign in'}
            </button>
            {busy && (
              <span role="status" className="login-intro">
                Verifying your credentials…
              </span>
            )}
          </form>
        )}
        <p className="login-help">Need an account? Contact your workspace administrator.</p>
      </section>
      <p className="login-footer">OpsIQ · Northstar Technology Services</p>
    </main>
  );
}
