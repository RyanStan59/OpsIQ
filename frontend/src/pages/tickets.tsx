import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus, X } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { apiGet, apiPost } from '../api/client';
import { TicketEditor } from '../components/tickets/ticket-editor';
import { EmptyState, ErrorState, LoadingState } from '../components/ui/states';
import type {
  Ticket,
  TicketCategory,
  TicketCreateInput,
  TicketListResponse,
  TicketPriority,
} from '../types/api';

const ticketQueryKey = ['tickets'] as const;

const categories: { value: TicketCategory; label: string }[] = [
  { value: 'hardware', label: 'Hardware' },
  { value: 'software', label: 'Software' },
  { value: 'access', label: 'Access' },
  { value: 'network', label: 'Network' },
  { value: 'other', label: 'Other' },
];

const priorities: { value: TicketPriority; label: string }[] = [
  { value: 'low', label: 'Low' },
  { value: 'normal', label: 'Normal' },
  { value: 'high', label: 'High' },
  { value: 'urgent', label: 'Urgent' },
];

function formatLabel(value: string): string {
  return value.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function formatTicketNumber(number: number): string {
  return `OPS-${String(number).padStart(6, '0')}`;
}

function TicketForm({
  busy,
  error,
  onCancel,
  onSubmit,
}: {
  busy: boolean;
  error?: string;
  onCancel: () => void;
  onSubmit: (ticket: TicketCreateInput) => void;
}) {
  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    onSubmit({
      requester_name: String(values.get('requester_name') ?? ''),
      requester_email: String(values.get('requester_email') ?? ''),
      title: String(values.get('title') ?? ''),
      description: String(values.get('description') ?? ''),
      category: String(values.get('category') ?? '') as TicketCategory,
      priority: String(values.get('priority') ?? 'normal') as TicketPriority,
    });
  }

  return (
    <section className="ticket-composer" aria-labelledby="ticket-form-title">
      <div className="ticket-composer-heading">
        <div>
          <h2 id="ticket-form-title">New service ticket</h2>
          <p>Capture the request and its initial priority.</p>
        </div>
        <button className="icon-button" type="button" onClick={onCancel} aria-label="Close form">
          <X size={18} />
        </button>
      </div>
      <form className="ticket-form" onSubmit={handleSubmit}>
        <div className="ticket-field">
          <label htmlFor="requester_name">Requester name</label>
          <input
            id="requester_name"
            name="requester_name"
            autoComplete="name"
            required
            minLength={2}
            maxLength={200}
          />
        </div>
        <div className="ticket-field">
          <label htmlFor="requester_email">Requester email</label>
          <input
            id="requester_email"
            name="requester_email"
            type="email"
            autoComplete="email"
            required
            maxLength={320}
          />
        </div>
        <div className="ticket-field ticket-field-wide">
          <label htmlFor="ticket_title">Summary</label>
          <input id="ticket_title" name="title" required minLength={4} maxLength={160} />
        </div>
        <div className="ticket-field">
          <label htmlFor="ticket_category">Category</label>
          <select id="ticket_category" name="category" defaultValue="" required>
            <option value="" disabled>
              Select category
            </option>
            {categories.map((category) => (
              <option key={category.value} value={category.value}>
                {category.label}
              </option>
            ))}
          </select>
        </div>
        <div className="ticket-field">
          <label htmlFor="ticket_priority">Priority</label>
          <select id="ticket_priority" name="priority" defaultValue="normal" required>
            {priorities.map((priority) => (
              <option key={priority.value} value={priority.value}>
                {priority.label}
              </option>
            ))}
          </select>
        </div>
        <div className="ticket-field ticket-field-wide">
          <label htmlFor="ticket_description">Description</label>
          <textarea
            id="ticket_description"
            name="description"
            required
            maxLength={10_000}
            rows={4}
          />
        </div>
        {error && <ErrorState message={error} />}
        <div className="ticket-form-actions ticket-field-wide">
          <button className="secondary-button ticket-cancel" type="button" onClick={onCancel}>
            Cancel
          </button>
          <button className="primary-button" type="submit" disabled={busy}>
            {busy ? 'Creating…' : 'Create ticket'}
          </button>
        </div>
      </form>
    </section>
  );
}

function TicketTable({
  tickets,
  total,
  onManage,
}: {
  tickets: Ticket[];
  total: number;
  onManage: (ticketId: string) => void;
}) {
  return (
    <section className="ticket-list-section" aria-labelledby="ticket-list-title">
      <div className="ticket-list-heading">
        <h2 id="ticket-list-title">Recent tickets</h2>
        <span>{total} total</span>
      </div>
      <div className="ticket-table-wrap">
        <table className="ticket-table">
          <thead>
            <tr>
              <th scope="col">Ticket</th>
              <th scope="col">Request</th>
              <th scope="col">Category</th>
              <th scope="col">Priority</th>
              <th scope="col">Status</th>
              <th scope="col">Assignee</th>
              <th scope="col">Created</th>
              <th scope="col">Actions</th>
            </tr>
          </thead>
          <tbody>
            {tickets.map((ticket) => (
              <tr key={ticket.id}>
                <td className="ticket-number">{formatTicketNumber(ticket.ticket_number)}</td>
                <td>
                  <strong className="ticket-subject">{ticket.title}</strong>
                  <span className="ticket-requester">
                    {ticket.requester_name} · {ticket.requester_email}
                  </span>
                </td>
                <td>{formatLabel(ticket.category)}</td>
                <td>
                  <span className={`ticket-badge priority-${ticket.priority}`}>
                    {formatLabel(ticket.priority)}
                  </span>
                </td>
                <td>
                  <span className={`ticket-badge status-${ticket.status}`}>
                    {formatLabel(ticket.status)}
                  </span>
                </td>
                <td>
                  {ticket.assignee?.full_name ?? 'Unassigned'}
                  {ticket.assignee && !ticket.assignee.active ? ' (inactive)' : ''}
                </td>
                <td>
                  <time dateTime={ticket.created_at}>
                    {new Intl.DateTimeFormat(undefined, {
                      dateStyle: 'medium',
                      timeStyle: 'short',
                    }).format(new Date(ticket.created_at))}
                  </time>
                </td>
                <td>
                  <button
                    className="text-button"
                    onClick={() => onManage(ticket.id)}
                    aria-label={`Manage ${formatTicketNumber(ticket.ticket_number)}`}
                  >
                    Manage
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function TicketsPage() {
  const queryClient = useQueryClient();
  const [formOpen, setFormOpen] = useState(false);
  const [selectedTicketId, setSelectedTicketId] = useState<string | null>(null);
  const ticketsQuery = useQuery({
    queryKey: ticketQueryKey,
    queryFn: ({ signal }) => apiGet<TicketListResponse>('tickets?limit=50', signal),
  });
  const createMutation = useMutation({
    mutationFn: (ticket: TicketCreateInput) =>
      apiPost<Ticket, TicketCreateInput>('tickets', ticket),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ticketQueryKey });
      setFormOpen(false);
    },
  });

  return (
    <>
      <div className="page-heading ticket-page-heading">
        <div>
          <h1>Service tickets</h1>
          <p>Capture requests, assign owners, and move service work forward.</p>
        </div>
        <button className="primary-button" onClick={() => setFormOpen(true)}>
          <Plus size={17} />
          New ticket
        </button>
      </div>

      {formOpen && (
        <TicketForm
          busy={createMutation.isPending}
          error={createMutation.error?.message}
          onCancel={() => {
            createMutation.reset();
            setFormOpen(false);
          }}
          onSubmit={(ticket) => createMutation.mutate(ticket)}
        />
      )}

      {selectedTicketId && (
        <TicketEditor
          key={selectedTicketId}
          ticketId={selectedTicketId}
          onClose={() => setSelectedTicketId(null)}
        />
      )}
      {ticketsQuery.isPending && <LoadingState label="Loading service tickets…" />}
      {ticketsQuery.isError && (
        <ErrorState
          message={ticketsQuery.error.message}
          onRetry={() => void ticketsQuery.refetch()}
        />
      )}
      {ticketsQuery.isSuccess && ticketsQuery.data.total === 0 && !formOpen && (
        <div className="ticket-empty">
          <EmptyState
            title="No service tickets yet"
            description="New requests appear here after you create them. Tickets use synthetic demo data only."
            action={
              <button className="primary-button" onClick={() => setFormOpen(true)}>
                <Plus size={17} />
                Create ticket
              </button>
            }
          />
        </div>
      )}
      {ticketsQuery.isSuccess && ticketsQuery.data.total > 0 && (
        <TicketTable
          tickets={ticketsQuery.data.items}
          total={ticketsQuery.data.total}
          onManage={setSelectedTicketId}
        />
      )}
    </>
  );
}
