import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { apiGet, apiPatch } from '../../api/client';
import type {
  AssigneeListResponse,
  Ticket,
  TicketHistoryEntry,
  TicketHistoryResponse,
  TicketListResponse,
  TicketStatus,
} from '../../types/api';
import { ErrorState, LoadingState } from '../ui/states';

function label(value: string): string {
  return value.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function historyLabel(event: TicketHistoryEntry): string {
  if (event.change_type === 'status') {
    return `Status: ${label(event.old_value ?? '')} → ${label(event.new_value ?? '')}`;
  }
  return event.new_value === null
    ? 'Assignment cleared'
    : event.old_value === null
      ? 'Ticket assigned'
      : 'Assignee changed';
}

type Change =
  { kind: 'assignment'; assignee_id: string | null } | { kind: 'status'; status: TicketStatus };

function TicketControls({ ticket, onClose }: { ticket: Ticket; onClose: () => void }) {
  const queryClient = useQueryClient();
  const currentAssigneeId = ticket.assignee_id ?? '';
  const [assignment, setAssignment] = useState({
    base: currentAssigneeId,
    value: currentAssigneeId,
  });
  const assigneeId = assignment.base === currentAssigneeId ? assignment.value : currentAssigneeId;
  const [nextStatus, setNextStatus] = useState<TicketStatus | ''>('');
  const selectedStatus =
    nextStatus && ticket.allowed_statuses.includes(nextStatus) ? nextStatus : '';
  const [search, setSearch] = useState('');
  const [assigneeOffset, setAssigneeOffset] = useState(0);
  const [success, setSuccess] = useState('');
  const closed = ticket.status === 'closed';
  const assignees = useQuery({
    queryKey: ['ticket-assignees', search, assigneeOffset],
    queryFn: ({ signal }) =>
      apiGet<AssigneeListResponse>(
        `tickets/assignees?limit=50&offset=${assigneeOffset}&search=${encodeURIComponent(search)}`,
        signal,
      ),
    enabled: !closed,
  });
  const history = useQuery({
    queryKey: ['ticket-history', ticket.id],
    queryFn: ({ signal }) =>
      apiGet<TicketHistoryResponse>(`tickets/${ticket.id}/history?limit=10`, signal),
  });

  const mutation = useMutation({
    mutationFn: (change: Change) =>
      change.kind === 'assignment'
        ? apiPatch<Ticket, { assignee_id: string | null }>(`tickets/${ticket.id}/assignment`, {
            assignee_id: change.assignee_id,
          })
        : apiPatch<Ticket, { status: TicketStatus }>(`tickets/${ticket.id}/status`, {
            status: change.status,
          }),
    onSuccess: async (updated, change) => {
      setAssignment({ base: updated.assignee_id ?? '', value: updated.assignee_id ?? '' });
      setNextStatus('');
      queryClient.setQueryData(['ticket', ticket.id], updated);
      // Show the committed response immediately, then reconcile all affected queries.
      queryClient.setQueriesData<TicketListResponse>({ queryKey: ['tickets'] }, (previous) =>
        previous
          ? {
              ...previous,
              items: previous.items.map((item) => (item.id === updated.id ? updated : item)),
            }
          : previous,
      );
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['tickets'] }),
        queryClient.invalidateQueries({ queryKey: ['ticket', ticket.id] }),
        queryClient.invalidateQueries({ queryKey: ['ticket-history', ticket.id] }),
      ]);
      setSuccess(change.kind === 'assignment' ? 'Assignment saved.' : 'Status updated.');
    },
    onError: async () => {
      // Another writer may have closed the ticket or made a proposed transition invalid.
      setNextStatus('');
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['tickets'] }),
        queryClient.invalidateQueries({ queryKey: ['ticket', ticket.id] }),
        queryClient.invalidateQueries({ queryKey: ['ticket-assignees'] }),
        queryClient.invalidateQueries({ queryKey: ['ticket-history', ticket.id] }),
      ]);
    },
  });

  const options = assignees.data?.items ?? [];
  const currentNotListed =
    ticket.assignee && !options.some((user) => user.id === ticket.assignee_id);

  function save(change: Change) {
    setSuccess('');
    mutation.mutate(change);
  }

  return (
    <section className="ticket-composer ticket-editor" aria-labelledby="ticket-editor-title">
      <div className="ticket-composer-heading">
        <div>
          <h2 id="ticket-editor-title">
            Manage OPS-{String(ticket.ticket_number).padStart(6, '0')}
          </h2>
          <p>{ticket.title}</p>
          <p>
            Current status: {label(ticket.status)} · Assignee:{' '}
            {ticket.assignee?.full_name ?? 'Unassigned'}
            {ticket.assignee && !ticket.assignee.active ? ' (inactive)' : ''}
          </p>
        </div>
        <button className="secondary-button" onClick={onClose} disabled={mutation.isPending}>
          Close ticket controls
        </button>
      </div>
      {closed ? (
        <p className="ticket-note">Closed tickets cannot change status or assignment.</p>
      ) : (
        <div className="ticket-update-grid">
          <form
            className="ticket-update-form"
            onSubmit={(event) => {
              event.preventDefault();
              save({ kind: 'assignment', assignee_id: assigneeId || null });
            }}
          >
            <div className="ticket-field">
              <label htmlFor="assignee-search">Find active user</label>
              <input
                id="assignee-search"
                value={search}
                maxLength={100}
                onChange={(event) => {
                  setSearch(event.target.value);
                  setAssigneeOffset(0);
                  setAssignment({ base: currentAssigneeId, value: currentAssigneeId });
                }}
                disabled={mutation.isPending}
              />
            </div>
            {assignees.isPending && <LoadingState label="Loading active users…" />}
            {assignees.isError && (
              <ErrorState
                message="Could not load active users."
                onRetry={() => void assignees.refetch()}
              />
            )}
            {assignees.data && (
              <p className="ticket-note">
                {assignees.data.total === 0
                  ? 'No matching active users. Unassignment remains available.'
                  : `Showing ${assigneeOffset + 1}–${assigneeOffset + options.length} of ${assignees.data.total} active users.`}
              </p>
            )}
            <div className="ticket-form-actions" aria-label="Active user pages">
              <button
                type="button"
                className="secondary-button"
                disabled={mutation.isPending || assignees.isFetching || assigneeOffset === 0}
                onClick={() => {
                  setAssigneeOffset((offset) => Math.max(0, offset - 50));
                  setAssignment({ base: currentAssigneeId, value: currentAssigneeId });
                }}
              >
                Previous users
              </button>
              <button
                type="button"
                className="secondary-button"
                disabled={
                  mutation.isPending ||
                  assignees.isFetching ||
                  !assignees.data ||
                  assigneeOffset + 50 >= assignees.data.total
                }
                onClick={() => {
                  setAssigneeOffset((offset) => offset + 50);
                  setAssignment({ base: currentAssigneeId, value: currentAssigneeId });
                }}
              >
                Next users
              </button>
            </div>
            <div className="ticket-field">
              <label htmlFor="ticket-assignee">Assignee</label>
              <select
                id="ticket-assignee"
                value={assigneeId}
                onChange={(event) =>
                  setAssignment({ base: currentAssigneeId, value: event.target.value })
                }
                disabled={mutation.isPending}
              >
                <option value="">Unassigned</option>
                {currentNotListed && ticket.assignee && (
                  <option value={ticket.assignee.id} disabled={!ticket.assignee.active}>
                    {ticket.assignee.full_name}
                    {ticket.assignee.active ? ' (current)' : ' (inactive)'}
                  </option>
                )}
                {options.map((user) => (
                  <option key={user.id} value={user.id}>
                    {user.full_name}
                  </option>
                ))}
              </select>
            </div>
            <button
              className="primary-button"
              disabled={mutation.isPending || assigneeId === (ticket.assignee_id ?? '')}
            >
              Save assignment
            </button>
          </form>
          <form
            className="ticket-update-form"
            onSubmit={(event) => {
              event.preventDefault();
              if (selectedStatus) save({ kind: 'status', status: selectedStatus });
            }}
          >
            <div className="ticket-field">
              <label htmlFor="ticket-next-status">Next status</label>
              <select
                id="ticket-next-status"
                value={selectedStatus}
                required
                onChange={(event) => setNextStatus(event.target.value as TicketStatus)}
                disabled={mutation.isPending}
              >
                <option value="" disabled>
                  Select next status
                </option>
                {ticket.allowed_statuses.map((status) => (
                  <option key={status} value={status}>
                    {label(status)}
                  </option>
                ))}
              </select>
            </div>
            <p className="ticket-note">Only allowed transitions appear. Assignment is optional.</p>
            <button className="primary-button" disabled={mutation.isPending || !selectedStatus}>
              Update status
            </button>
          </form>
        </div>
      )}
      {mutation.isPending && <LoadingState label="Saving ticket change…" />}
      {mutation.isError && <ErrorState message={mutation.error.message} />}
      {success && (
        <p className="ticket-success" role="status">
          {success}
        </p>
      )}
      <div className="ticket-history">
        <h3>Recent changes</h3>
        <p className="ticket-note">Latest 10 changes shown. Earlier changes may be unattributed.</p>
        {history.isPending && <LoadingState label="Loading change history…" />}
        {history.isError && (
          <ErrorState
            message="Could not load change history."
            onRetry={() => void history.refetch()}
          />
        )}
        {history.data?.total === 0 && (
          <p className="ticket-note">No assignment or status changes yet.</p>
        )}
        {history.data && (
          <ol>
            {history.data.items.map((event) => (
              <li key={event.id}>
                <span>{historyLabel(event)}</span>
                <small>
                  {event.actor_user_id
                    ? `Actor: ${event.actor_user_id}`
                    : 'Unattributed — authentication unavailable.'}
                </small>
                <time dateTime={event.created_at}>
                  {new Date(event.created_at).toLocaleString()}
                </time>
              </li>
            ))}
          </ol>
        )}
      </div>
    </section>
  );
}

export function TicketEditor({ ticketId, onClose }: { ticketId: string; onClose: () => void }) {
  const query = useQuery({
    queryKey: ['ticket', ticketId],
    queryFn: ({ signal }) => apiGet<Ticket>(`tickets/${ticketId}`, signal),
  });
  return (
    <>
      {query.isPending && <LoadingState label="Loading ticket controls…" />}
      {query.isError && (
        <div>
          <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
          {!query.data && (
            <button className="secondary-button" onClick={onClose}>
              Close ticket controls
            </button>
          )}
        </div>
      )}
      {query.data && <TicketControls ticket={query.data} onClose={onClose} />}
    </>
  );
}
