import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { resetCsrfToken, setCsrfToken } from '../api/client';
import { TicketsPage } from './tickets';

beforeEach(() => setCsrfToken('synthetic-csrf-for-isolated-ticket-tests'));
afterEach(() => {
  vi.unstubAllGlobals();
  resetCsrfToken();
});

function jsonResponse(body: unknown) {
  return { ok: true, json: async () => body };
}

function renderTickets() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <TicketsPage />
    </QueryClientProvider>,
  );
}

const ticket = {
  id: 'c1a09aa0-54de-41aa-8f45-bdb7b3a00123',
  ticket_number: 42,
  requester_name: 'Avery Sample',
  requester_email: 'avery@example.test',
  title: 'VPN access request',
  description: 'Please enable access to the Northstar VPN.',
  category: 'access',
  priority: 'high',
  status: 'open',
  created_at: '2026-10-19T14:30:00Z',
};

describe('Service tickets page', () => {
  it('shows records returned by the API', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ items: [ticket], total: 1, limit: 50, offset: 0 })),
    );

    renderTickets();

    expect(await screen.findByText('OPS-000042')).toBeInTheDocument();
    expect(screen.getByText('VPN access request')).toBeInTheDocument();
    expect(screen.getByText('High')).toBeInTheDocument();
  });

  it('creates a ticket and refreshes the list', async () => {
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ items: [], total: 0, limit: 50, offset: 0 }))
      .mockResolvedValueOnce(jsonResponse(ticket))
      .mockResolvedValueOnce(jsonResponse({ items: [ticket], total: 1, limit: 50, offset: 0 }));
    vi.stubGlobal('fetch', fetch);

    renderTickets();
    fireEvent.click(await screen.findByRole('button', { name: 'Create ticket' }));
    fireEvent.change(screen.getByLabelText('Requester name'), {
      target: { value: 'Avery Sample' },
    });
    fireEvent.change(screen.getByLabelText('Requester email'), {
      target: { value: 'avery@example.test' },
    });
    fireEvent.change(screen.getByLabelText('Summary'), {
      target: { value: 'VPN access request' },
    });
    fireEvent.change(screen.getByLabelText('Category'), { target: { value: 'access' } });
    fireEvent.change(screen.getByLabelText('Priority'), { target: { value: 'high' } });
    fireEvent.change(screen.getByLabelText('Description'), {
      target: { value: 'Please enable access to the Northstar VPN.' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Create ticket' }));

    expect(await screen.findByText('OPS-000042')).toBeInTheDocument();
    const postRequest = fetch.mock.calls[1][1] as RequestInit;
    expect(postRequest.method).toBe('POST');
    expect(JSON.parse(String(postRequest.body))).toMatchObject({
      requester_email: 'avery@example.test',
      category: 'access',
      priority: 'high',
    });
  });

  it('shows API failure and retries the list request', async () => {
    const fetch = vi
      .fn()
      .mockRejectedValueOnce(new TypeError('offline'))
      .mockResolvedValueOnce(jsonResponse({ items: [ticket], total: 1, limit: 50, offset: 0 }));
    vi.stubGlobal('fetch', fetch);

    renderTickets();

    expect(await screen.findByText('offline')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }));
    await waitFor(() => expect(screen.getByText('OPS-000042')).toBeInTheDocument());
  });
});
