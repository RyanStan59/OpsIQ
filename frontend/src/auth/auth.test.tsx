import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '../routes/app-routes';
import { apiPatch, resetCsrfToken, setCsrfToken } from '../api/client';
import { safeReturnTo } from './return-to';

const user = { id: '11111111-1111-4111-8111-111111111111', full_name: 'Avery Demo' };
function json(body: unknown, status = 200) {
  return new Response(status === 204 ? null : JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}
function error(status: number) {
  return json(
    { error: { code: 'test', message: 'Sanitized test failure', request_id: 'test' } },
    status,
  );
}
function setup(path = '/tickets', signedIn = false) {
  let authenticated = signedIn;
  let csrfCounter = 0;
  const fetch = vi.fn(async (input: string, init?: RequestInit): Promise<Response> => {
    const route = new URL(input).pathname;
    if (route.endsWith('/auth/me')) return authenticated ? json(user) : error(401);
    if (route.endsWith('/auth/csrf'))
      return json({ csrf_token: `synthetic-csrf-${++csrfCounter}` });
    if (route.endsWith('/auth/login')) {
      authenticated = true;
      return json(user);
    }
    if (route.endsWith('/auth/logout')) {
      authenticated = false;
      return json(null, 204);
    }
    if (route.endsWith('/health'))
      return json({ status: 'ok', service: 'opsiq-api', version: '0.1.0' });
    if (route.endsWith('/tickets'))
      return authenticated ? json({ items: [], total: 0, limit: 50, offset: 0 }) : error(401);
    throw new Error(`Unexpected test request ${route} ${init?.method ?? 'GET'}`);
  });
  vi.stubGlobal('fetch', fetch);
  const cache = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 }, mutations: { retry: false } },
  });
  function mount() {
    return render(
      <QueryClientProvider client={cache}>
        <MemoryRouter initialEntries={[path]}>
          <AppRoutes />
        </MemoryRouter>
      </QueryClientProvider>,
    );
  }
  return { fetch, cache, mount };
}

beforeEach(() => {
  resetCsrfToken();
  // jsdom lacks native dialog methods used by the existing responsive shell.
  HTMLDialogElement.prototype.close = vi.fn();
  HTMLDialogElement.prototype.showModal = vi.fn();
});
afterEach(() => {
  vi.unstubAllGlobals();
  resetCsrfToken();
});

async function fillLogin() {
  fireEvent.change(await screen.findByLabelText('Work email'), {
    target: { value: 'avery@example.test' },
  });
  fireEvent.change(screen.getByLabelText('Password'), {
    target: { value: 'Synthetic test input only' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));
}

describe('Authentication flow', () => {
  it('waits for session restoration before firing business requests', async () => {
    const state = setup();
    let complete!: (value: Response) => void;
    state.fetch.mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          complete = resolve;
        }),
    );
    state.mount();
    expect(screen.getByText('Checking your session…')).toBeInTheDocument();
    expect(state.fetch).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole('heading', { name: 'Service tickets' })).not.toBeInTheDocument();
    await act(async () => complete(error(401)));
    expect(await screen.findByRole('heading', { name: 'Sign in to OpsIQ' })).toBeInTheDocument();
    expect(state.fetch.mock.calls.every(([url]) => !url.includes('/tickets'))).toBe(true);
  });

  it('logs in with cookies/CSRF, returns to deep link, then revokes session and clears caches', async () => {
    const state = setup('/tickets');
    state.mount();
    await fillLogin();
    expect(await screen.findByRole('heading', { name: 'Service tickets' })).toBeInTheDocument();
    expect(screen.getByText(user.full_name)).toBeInTheDocument();
    const login = state.fetch.mock.calls.find(([url]) => url.endsWith('/auth/login'))!;
    expect(login[1]?.credentials).toBe('include');
    expect(login[1]?.headers).toMatchObject({ 'X-CSRF-Token': 'synthetic-csrf-1' });
    state.cache.setQueryData(['ticket', 'private'], { title: 'Previous user data' });
    fireEvent.click(screen.getByRole('button', { name: 'Sign out' }));
    expect(await screen.findByRole('heading', { name: 'Sign in to OpsIQ' })).toBeInTheDocument();
    expect(state.cache.getQueryData(['ticket', 'private'])).toBeUndefined();
    expect(state.cache.getQueryData(['tickets'])).toBeUndefined();
    expect(state.cache.getQueryData(['auth'])).toBeNull();
    const logout = state.fetch.mock.calls.find(([url]) => url.endsWith('/auth/logout'))!;
    expect(logout[1]?.headers).toMatchObject({ 'X-CSRF-Token': 'synthetic-csrf-2' });
    expect(localStorage.getItem('password')).toBeNull();
    expect(sessionStorage.getItem('csrf_token')).toBeNull();
  });

  it('restores a signed-in session on refresh', async () => {
    const state = setup('/tickets', true);
    state.mount();
    expect(await screen.findByRole('heading', { name: 'Service tickets' })).toBeInTheDocument();
    expect(state.fetch.mock.calls.some(([url]) => url.endsWith('/auth/login'))).toBe(false);
    expect(state.fetch.mock.calls[0][1]?.credentials).toBe('include');
  });

  it('handles session expiry without retaining business caches', async () => {
    const state = setup('/tickets', true);
    const read = state.fetch.getMockImplementation()!;
    state.fetch.mockImplementation((url, init) =>
      url.includes('/tickets') ? Promise.resolve(error(401)) : read(url, init),
    );
    state.mount();
    expect(await screen.findByRole('heading', { name: 'Sign in to OpsIQ' })).toBeInTheDocument();
    await waitFor(() => expect(state.cache.getQueryData(['tickets'])).toBeUndefined());
  });

  it.each([401, 503, 429])(
    'shows safe login failure for HTTP %s and clears password',
    async (status) => {
      const state = setup('/login');
      const read = state.fetch.getMockImplementation()!;
      state.fetch.mockImplementation((url, init) =>
        url.endsWith('/auth/login') ? Promise.resolve(error(status)) : read(url, init),
      );
      state.mount();
      await fillLogin();
      const expected =
        status === 401
          ? 'Email or password is incorrect.'
          : status === 429
            ? 'Too many attempts. Please try again later.'
            : 'Sign-in service is unavailable. Please try again.';
      expect(await screen.findByRole('alert')).toHaveTextContent(expected);
      expect(screen.getByLabelText('Password')).toHaveValue('');
      expect(screen.queryByText('Sanitized test failure')).not.toBeInTheDocument();
    },
  );

  it('retries failed auth restoration without flashing protected content', async () => {
    const state = setup('/tickets', true);
    state.fetch.mockRejectedValueOnce(new TypeError('offline'));
    state.mount();
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not check your session.');
    expect(screen.queryByRole('heading', { name: 'Service tickets' })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }));
    expect(await screen.findByRole('heading', { name: 'Service tickets' })).toBeInTheDocument();
  });

  it('shows password only on explicit toggle', async () => {
    const state = setup('/login');
    state.mount();
    const password = await screen.findByLabelText('Password');
    expect(password).toHaveAttribute('type', 'password');
    fireEvent.click(screen.getByRole('button', { name: 'Show password' }));
    expect(password).toHaveAttribute('type', 'text');
    fireEvent.click(screen.getByRole('button', { name: 'Hide password' }));
    expect(password).toHaveAttribute('type', 'password');
  });

  it('clears business caches when another tab changes the signed-in identity', async () => {
    const state = setup('/tickets', true);
    state.mount();
    await screen.findByText(user.full_name);
    state.cache.setQueryData(['ticket', 'old-user'], { title: 'Old user data' });
    const read = state.fetch.getMockImplementation()!;
    state.fetch.mockImplementation((url, init) =>
      url.endsWith('/auth/me')
        ? Promise.resolve(
            json({ ...user, id: '22222222-2222-4222-8222-222222222222', full_name: 'Blair Demo' }),
          )
        : read(url, init),
    );
    await act(async () => {
      await state.cache.invalidateQueries({ queryKey: ['auth'] });
    });
    expect(await screen.findByText('Blair Demo')).toBeInTheDocument();
    expect(state.cache.getQueryData(['ticket', 'old-user'])).toBeUndefined();
  });

  it('retains session and reports failed logout until retry succeeds', async () => {
    const state = setup('/tickets', true);
    state.mount();
    await screen.findByText(user.full_name);
    const read = state.fetch.getMockImplementation()!;
    state.fetch.mockImplementation((url, init) =>
      url.endsWith('/auth/logout') ? Promise.resolve(error(503)) : read(url, init),
    );
    fireEvent.click(screen.getByRole('button', { name: 'Sign out' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not sign out.');
    expect(screen.getByText(user.full_name)).toBeInTheDocument();
    state.fetch.mockImplementation(read);
    fireEvent.click(screen.getByRole('button', { name: 'Sign out' }));
    expect(await screen.findByRole('heading', { name: 'Sign in to OpsIQ' })).toBeInTheDocument();
  });

  it('discards a ticket write response arriving after a session change', async () => {
    setCsrfToken('synthetic-csrf');
    let complete!: (value: Response) => void;
    vi.stubGlobal(
      'fetch',
      vi.fn(
        () =>
          new Promise<Response>((resolve) => {
            complete = resolve;
          }),
      ),
    );
    const pending = apiPatch('tickets/demo/status', { status: 'resolved' });
    await waitFor(() => expect(complete).toBeDefined());
    const assertion = expect(pending).rejects.toThrow('Session changed.');
    resetCsrfToken();
    complete(json({ status: 'resolved' }));
    await assertion;
  });
});

it.each([
  'https://evil.example',
  '//evil.example',
  '/\\evil.example',
  '/login',
  'javascript:alert(1)',
  '/\t/evil.example',
])('rejects unsafe return target %s', (target) => {
  expect(safeReturnTo(target)).toBe('/dashboard');
});
it('accepts internal return path', () =>
  expect(safeReturnTo('/tickets?limit=5')).toBe('/tickets?limit=5'));
