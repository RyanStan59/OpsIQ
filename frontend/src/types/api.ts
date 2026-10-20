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
}

export interface TicketListResponse {
  items: Ticket[];
  total: number;
  limit: number;
  offset: number;
}
