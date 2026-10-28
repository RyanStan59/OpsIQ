export interface HealthResponse {
  status: 'ok';
  service: string;
  version: string;
}

export interface ApiErrorBody {
  error: { code: string; message: string; request_id: string };
}

export type TicketCategory = 'hardware' | 'software' | 'access' | 'network' | 'other';
export type TicketPriority = 'low' | 'normal' | 'high' | 'urgent';
export type TicketStatus = 'open' | 'in_progress' | 'waiting' | 'resolved' | 'closed';

export interface TicketCreateInput {
  requester_name: string;
  requester_email: string;
  title: string;
  description: string;
  category: TicketCategory;
  priority: TicketPriority;
}

export interface Ticket extends TicketCreateInput {
  id: string;
  ticket_number: number;
  status: TicketStatus;
  created_at: string;
  assignee_id: string | null;
  assignee: TicketAssignee | null;
  allowed_statuses: TicketStatus[];
}

export interface TicketAssignee {
  id: string;
  full_name: string;
  active: boolean;
}

export interface AssigneeListResponse {
  items: TicketAssignee[];
  total: number;
  limit: number;
  offset: number;
}

export interface TicketHistoryEntry {
  id: string;
  sequence: number;
  ticket_id: string;
  change_type: 'assignment' | 'status';
  old_value: string | null;
  new_value: string | null;
  actor_user_id: string | null;
  created_at: string;
}

export interface TicketHistoryResponse {
  items: TicketHistoryEntry[];
  total: number;
  limit: number;
  offset: number;
}

export interface TicketListResponse {
  items: Ticket[];
  total: number;
  limit: number;
  offset: number;
}
