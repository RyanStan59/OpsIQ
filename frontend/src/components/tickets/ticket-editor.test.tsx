import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { resetCsrfToken, setCsrfToken } from '../../api/client';
import { TicketsPage } from '../../pages/tickets';
import type { Ticket, TicketAssignee, TicketHistoryEntry } from '../../types/api';

const user: TicketAssignee = {
  id: 'd7693408-32c2-48ce-b2ee-552e4d21abf2',
  full_name: 'Blair Synthetic',
  active: true,
};
const original: Ticket = {
  id: 'c1a09aa0-54de-41aa-8f45-bdb7b3a00123',
  ticket_number: 42,
  requester_name: 'Avery Synthetic',
  requester_email: 'avery@example.test',
  title: 'Synthetic VPN request',
  description: 'Synthetic test data only.',
  category: 'access',
  priority: 'normal',
  status: 'open',
  created_at: '2026-10-20T14:30:00Z',
  assignee_id: null,
  assignee: null,
  allowed_statuses: ['in_progress', 'waiting', 'resolved'],
};

function json(body: unknown, status = 200) {
  return { ok: status < 400, status, json: async () => structuredClone(body) };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => {
    resolve = done;
  });
  return { promise, resolve };
}

function setup(overrides: Partial<Ticket> = {}) {
  let ticket = { ...original, ...overrides };
  let history: TicketHistoryEntry[] = [];
  const fetch = vi.fn(async (input: string, init?: RequestInit) => {
    const url = new URL(input);
    if (init?.method === 'PATCH') {
      throw new Error('Test must explicitly handle writes');
    }
    if (url.pathname.endsWith('/assignees')) {
      return json({ items: [user], total: 1, limit: 50, offset: 0 });
    }
    if (url.pathname.endsWith('/history')) {
      return json({ items: history, total: history.length, limit: 10, offset: 0 });
    }
    if (url.pathname.endsWith(ticket.id)) return json(ticket);
    return json({ items: [ticket], total: 1, limit: 50, offset: 0 });
  });
  vi.stubGlobal('fetch', fetch);
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 }, mutations: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <TicketsPage />
    </QueryClientProvider>,
  );
  return {
    fetch,
    setTicket: (updated: Ticket) => {
      ticket = updated;
    },
    setHistory: (entries: TicketHistoryEntry[]) => {
      history = entries;
    },
  };
}

async function openControls() {
  fireEvent.click(await screen.findByRole('button', { name: 'Manage OPS-000042' }));
  return screen.findByRole('region', { name: 'Manage OPS-000042' });
}

beforeEach(() => setCsrfToken('synthetic-csrf-for-isolated-ticket-tests'));
afterEach(() => {
  vi.unstubAllGlobals();
  resetCsrfToken();
});

describe('Ticket assignment and lifecycle controls', () => {
  it('assigns an active user, shows pending/success, and refreshes list, detail and history', async () => {
    const state = setup();
    await openControls();
    await screen.findByRole('option', { name: user.full_name });
    fireEvent.change(screen.getByLabelText('Assignee'), { target: { value: user.id } });
    const write = deferred<ReturnType<typeof json>>();
    state.fetch.mockImplementationOnce(() => write.promise);
    fireEvent.click(screen.getByRole('button', { name: 'Save assignment' }));
    expect(await screen.findByText('Saving ticket change…')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Save assignment' })).toBeDisabled();
    expect(screen.getByLabelText('Next status')).toBeDisabled();
    const patch = state.fetch.mock.calls.find(([, init]) => init?.method === 'PATCH');
    expect(patch?.[0]).toMatch(/\/assignment$/);
    expect(JSON.parse(String(patch?.[1]?.body))).toEqual({ assignee_id: user.id });

    const updated = { ...original, assignee_id: user.id, assignee: user };
    state.setTicket(updated);
    state.setHistory([
      {
        id: 'synthetic-event',
        sequence: 1,
        ticket_id: original.id,
        change_type: 'assignment',
        old_value: null,
        new_value: user.id,
        actor_user_id: null,
        created_at: original.created_at,
      },
    ]);
    await act(async () => write.resolve(json(updated)));
    expect(await screen.findByText('Assignment saved.')).toBeInTheDocument();
    expect(screen.getByText('Ticket assigned')).toBeInTheDocument();
    expect(screen.getByText(/Unattributed — authentication unavailable/)).toBeInTheDocument();
    expect(within(screen.getByRole('table')).getByText(user.full_name)).toBeInTheDocument();
    expect(screen.getByLabelText('Assignee')).toHaveValue(user.id);
    for (const suffix of ['tickets?limit=50', original.id, `${original.id}/history?limit=10`]) {
      expect(state.fetch.mock.calls.filter(([url]) => url.endsWith(suffix))).toHaveLength(2);
    }
  });

  it('allows explicit unassignment when no active users match', async () => {
    const inactive = { ...user, active: false };
    const state = setup({ assignee_id: user.id, assignee: inactive });
    const read = state.fetch.getMockImplementation()!;
    state.fetch.mockImplementation(async (url, init) =>
      url.includes('/assignees')
        ? json({ items: [], total: 0, limit: 50, offset: 0 })
        : read(url, init),
    );
    await openControls();
    expect(await screen.findByText(/No matching active users/)).toBeInTheDocument();
    expect(screen.getByRole('option', { name: `${user.full_name} (inactive)` })).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Assignee'), { target: { value: '' } });
    state.fetch.mockImplementationOnce(async () => {
      state.setTicket(original);
      return json(original);
    });
    fireEvent.click(screen.getByRole('button', { name: 'Save assignment' }));
    expect(await screen.findByText('Assignment saved.')).toBeInTheDocument();
    const patch = state.fetch.mock.calls.find(([, init]) => init?.method === 'PATCH');
    expect(JSON.parse(String(patch?.[1]?.body))).toEqual({ assignee_id: null });
    expect(within(screen.getByRole('table')).getByText('Unassigned')).toBeInTheDocument();
  });

  it('offers only allowed statuses and refreshes them after a successful update', async () => {
    const state = setup();
    await openControls();
    const select = screen.getByLabelText('Next status');
    expect(
      within(select)
        .getAllByRole('option')
        .map((option) => option.textContent),
    ).toEqual(['Select next status', 'In Progress', 'Waiting', 'Resolved']);
    fireEvent.change(select, { target: { value: 'resolved' } });
    const updated: Ticket = {
      ...original,
      status: 'resolved',
      allowed_statuses: ['in_progress', 'closed'],
    };
    state.fetch.mockImplementationOnce(async () => {
      state.setTicket(updated);
      return json(updated);
    });
    fireEvent.click(screen.getByRole('button', { name: 'Update status' }));
    expect(await screen.findByText('Status updated.')).toBeInTheDocument();
    const patch = state.fetch.mock.calls.find(([, init]) => init?.method === 'PATCH');
    expect(patch?.[0]).toMatch(/\/status$/);
    expect(JSON.parse(String(patch?.[1]?.body))).toEqual({ status: 'resolved' });
    expect(within(screen.getByRole('table')).getByText('Resolved')).toBeInTheDocument();
    expect(within(select).getByRole('option', { name: 'Closed' })).toBeInTheDocument();
    expect(within(select).queryByRole('option', { name: 'Waiting' })).not.toBeInTheDocument();
  });

  it('shows a terminal closed ticket without assignment or status controls', async () => {
    const state = setup({ status: 'closed', allowed_statuses: [] });
    await openControls();
    expect(
      screen.getByText('Closed tickets cannot change status or assignment.'),
    ).toBeInTheDocument();
    expect(screen.queryByLabelText('Next status')).not.toBeInTheDocument();
    expect(screen.queryByLabelText('Assignee')).not.toBeInTheDocument();
    expect(state.fetch.mock.calls.some(([url]) => url.includes('/assignees'))).toBe(false);
  });

  it('reports a rejected transition and refreshes a concurrently closed ticket', async () => {
    const state = setup({ status: 'resolved', allowed_statuses: ['in_progress', 'closed'] });
    await openControls();
    fireEvent.change(screen.getByLabelText('Next status'), { target: { value: 'in_progress' } });
    state.fetch.mockImplementationOnce(async () => {
      state.setTicket({ ...original, status: 'closed', allowed_statuses: [] });
      state.setHistory([
        {
          id: 'concurrent-close',
          sequence: 2,
          ticket_id: original.id,
          change_type: 'status',
          old_value: 'resolved',
          new_value: 'closed',
          actor_user_id: null,
          created_at: original.created_at,
        },
      ]);
      return json(
        {
          error: {
            code: 'transition_not_allowed',
            message: 'This status transition is not allowed.',
            request_id: 'test',
          },
        },
        409,
      );
    });
    fireEvent.click(screen.getByRole('button', { name: 'Update status' }));
    expect(await screen.findByText('This status transition is not allowed.')).toBeInTheDocument();
    expect(
      screen.getByText('Closed tickets cannot change status or assignment.'),
    ).toBeInTheDocument();
    expect(screen.queryByText('Status updated.')).not.toBeInTheDocument();
    expect(within(screen.getByRole('table')).getByText('Closed')).toBeInTheDocument();
    expect(await screen.findByText('Status: Resolved → Closed')).toBeInTheDocument();
  });

  it('shows invalid-assignee errors without claiming success', async () => {
    const state = setup();
    await openControls();
    await screen.findByRole('option', { name: user.full_name });
    fireEvent.change(screen.getByLabelText('Assignee'), { target: { value: user.id } });
    state.fetch.mockResolvedValueOnce(
      json(
        {
          error: {
            code: 'invalid_assignee',
            message: 'Assignee must be an existing active user.',
            request_id: 'test',
          },
        },
        422,
      ),
    );
    fireEvent.click(screen.getByRole('button', { name: 'Save assignment' }));
    expect(
      await screen.findByText('Assignee must be an existing active user.'),
    ).toBeInTheDocument();
    expect(screen.queryByText('Assignment saved.')).not.toBeInTheDocument();
    expect(within(screen.getByRole('table')).getByText('Unassigned')).toBeInTheDocument();
  });

  it('handles detail loading, failure and retry', async () => {
    const state = setup();
    await screen.findByRole('button', { name: 'Manage OPS-000042' });
    const detail = deferred<ReturnType<typeof json>>();
    state.fetch.mockImplementationOnce(() => detail.promise);
    fireEvent.click(screen.getByRole('button', { name: 'Manage OPS-000042' }));
    expect(await screen.findByText('Loading ticket controls…')).toBeInTheDocument();
    await act(async () =>
      detail.resolve(
        json(
          {
            error: {
              code: 'ticket_not_found',
              message: 'Ticket not found.',
              request_id: 'test',
            },
          },
          404,
        ),
      ),
    );
    expect(await screen.findByText('Ticket not found.')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }));
    expect(await screen.findByLabelText('Next status')).toBeInTheDocument();
  });

  it('retries assignee loading without submitting assignment and supports name search', async () => {
    const state = setup();
    const read = state.fetch.getMockImplementation()!;
    let failed = false;
    state.fetch.mockImplementation(async (url, init) => {
      if (url.includes('/assignees') && !failed) {
        failed = true;
        throw new TypeError('offline');
      }
      return read(url, init);
    });
    await openControls();
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Could not load active users.');
    fireEvent.click(within(alert).getByRole('button', { name: 'Try again' }));
    await screen.findByRole('option', { name: user.full_name });
    expect(state.fetch.mock.calls.every(([, init]) => init?.method !== 'PATCH')).toBe(true);
    fireEvent.change(screen.getByLabelText('Assignee'), { target: { value: user.id } });
    fireEvent.change(screen.getByLabelText('Find active user'), { target: { value: 'Blair &' } });
    await waitFor(() =>
      expect(state.fetch.mock.calls.some(([url]) => url.endsWith('search=Blair%20%26'))).toBe(true),
    );
    expect(screen.getByLabelText('Assignee')).toHaveValue('');
    expect(screen.getByRole('button', { name: 'Save assignment' })).toBeDisabled();
  });

  it('retains the committed update if a subsequent detail refresh fails', async () => {
    const state = setup();
    await openControls();
    fireEvent.change(screen.getByLabelText('Next status'), { target: { value: 'resolved' } });
    const read = state.fetch.getMockImplementation()!;
    let saved = false;
    const updated: Ticket = {
      ...original,
      status: 'resolved',
      allowed_statuses: ['in_progress', 'closed'],
    };
    state.fetch.mockImplementation(async (url, init) => {
      if (init?.method === 'PATCH') {
        saved = true;
        state.setTicket(updated);
        return json(updated);
      }
      if (saved && url.endsWith(original.id)) throw new TypeError('Refresh unavailable');
      return read(url, init);
    });
    fireEvent.click(screen.getByRole('button', { name: 'Update status' }));
    expect(await screen.findByText('Status updated.')).toBeInTheDocument();
    expect(screen.getByText('Refresh unavailable')).toBeInTheDocument();
    expect(screen.getByText(/Current status: Resolved/)).toBeInTheDocument();
  });

  it('pages active users, assigns from a later page, and resets paging when searching', async () => {
    const state = setup();
    const read = state.fetch.getMockImplementation()!;
    const firstPage = Array.from({ length: 50 }, (_, index) => ({
      ...user,
      id: `10000000-0000-4000-8000-${String(index).padStart(12, '0')}`,
      full_name: 'Synthetic Duplicate',
    }));
    state.fetch.mockImplementation(async (url, init) => {
      if (url.includes('/assignees')) {
        const offset = Number(new URL(url).searchParams.get('offset'));
        return json({ items: offset === 0 ? firstPage : [user], total: 51, limit: 50, offset });
      }
      return read(url, init);
    });
    await openControls();
    expect(await screen.findByText('Showing 1–50 of 51 active users.')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Next users' }));
    await screen.findByRole('option', { name: user.full_name });
    expect(screen.getByText('Showing 51–51 of 51 active users.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Next users' })).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Assignee'), { target: { value: user.id } });
    state.fetch.mockImplementationOnce(async () => {
      const updated = { ...original, assignee_id: user.id, assignee: user };
      state.setTicket(updated);
      return json(updated);
    });
    fireEvent.click(screen.getByRole('button', { name: 'Save assignment' }));
    expect(await screen.findByText('Assignment saved.')).toBeInTheDocument();
    const patch = state.fetch.mock.calls.find(([, init]) => init?.method === 'PATCH');
    expect(JSON.parse(String(patch?.[1]?.body))).toEqual({ assignee_id: user.id });
    fireEvent.change(screen.getByLabelText('Find active user'), { target: { value: 'Synthetic' } });
    await waitFor(() =>
      expect(
        state.fetch.mock.calls.some(([url]) => url.endsWith('offset=0&search=Synthetic')),
      ).toBe(true),
    );
    expect(screen.getByRole('button', { name: 'Previous users' })).toBeDisabled();
  });
});
