import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { SystemStatus } from './system-status';

afterEach(() => vi.unstubAllGlobals());

function renderStatus() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 } } });
  return render(
    <QueryClientProvider client={client}>
      <SystemStatus />
    </QueryClientProvider>,
  );
}

describe('Backend connection indicator', () => {
  it('reports a healthy API response', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ status: 'ok', service: 'opsiq-api', version: '0.1.0' }),
      }),
    );
    renderStatus();
    expect(await screen.findByText('API connected')).toBeInTheDocument();
  });
  it('handles offline state and retries successfully', async () => {
    const fetch = vi
      .fn()
      .mockRejectedValueOnce(new TypeError('Failed to fetch'))
      .mockResolvedValue({
        ok: true,
        json: async () => ({ status: 'ok', service: 'opsiq-api', version: '0.1.0' }),
      });
    vi.stubGlobal('fetch', fetch);
    renderStatus();
    expect(await screen.findByText('API unreachable')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Retry API connection' }));
    await waitFor(() => expect(screen.getByText('API connected')).toBeInTheDocument());
  });
});
