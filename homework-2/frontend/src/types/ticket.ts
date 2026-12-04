export type TicketCategory =
  | 'account_access'
  | 'technical_issue'
  | 'billing_question'
  | 'feature_request'
  | 'bug_report'
  | 'other';

export type TicketPriority = 'urgent' | 'high' | 'medium' | 'low';

export type TicketStatus =
  | 'new'
  | 'in_progress'
  | 'waiting_customer'
  | 'resolved'
  | 'closed';

export type TicketSource = 'web_form' | 'email' | 'api' | 'chat' | 'phone';

export type DeviceType = 'desktop' | 'mobile' | 'tablet';

export interface TicketMetadata {
  source: TicketSource;
  browser: string;
  device_type: DeviceType;
}

export interface Ticket {
  id: string;
  customer_id: string;
  customer_email: string;
  customer_name: string;
  subject: string;
  description: string;
  category: TicketCategory;
  priority: TicketPriority;
  status: TicketStatus;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
  assigned_to: string | null;
  tags: string[];
  metadata: TicketMetadata;
  classification_confidence: number | null;
  classification_reasoning: string | null;
  classification_keywords: string[];
  classification_overridden: boolean;
}

export interface TicketCreatePayload {
  customer_id: string;
  customer_email: string;
  customer_name: string;
  subject: string;
  description: string;
  category?: TicketCategory | null;
  priority?: TicketPriority | null;
  status?: TicketStatus;
  assigned_to?: string | null;
  tags?: string[];
  metadata?: TicketMetadata;
  auto_classify?: boolean;
}

export interface TicketUpdatePayload {
  customer_id?: string;
  customer_email?: string;
  customer_name?: string;
  subject?: string;
  description?: string;
  category?: TicketCategory;
  priority?: TicketPriority;
  status?: TicketStatus;
  assigned_to?: string | null;
  tags?: string[];
  metadata?: TicketMetadata;
}

export interface TicketListResponse {
  items: Ticket[];
  total: number;
  limit: number;
  offset: number;
}

export interface ClassificationResult {
  ticket_id: string;
  category: TicketCategory;
  priority: TicketPriority;
  confidence: number;
  reasoning: string;
  keywords_found: string[];
}

export interface ImportErrorDetail {
  row: number;
  field: string;
  message: string;
}

export interface ImportSummary {
  total: number;
  successful: number;
  failed: number;
  imported_ids: string[];
  errors: ImportErrorDetail[];
}

export interface TicketFilters {
  category: TicketCategory | '';
  priority: TicketPriority | '';
  status: TicketStatus | '';
  search: string;
}

export const CATEGORY_OPTIONS: { value: TicketCategory; label: string }[] = [
  { value: 'account_access', label: 'Account Access' },
  { value: 'technical_issue', label: 'Technical Issue' },
  { value: 'billing_question', label: 'Billing Question' },
  { value: 'feature_request', label: 'Feature Request' },
  { value: 'bug_report', label: 'Bug Report' },
  { value: 'other', label: 'Other' },
];

export const PRIORITY_OPTIONS: { value: TicketPriority; label: string }[] = [
  { value: 'urgent', label: 'Urgent' },
  { value: 'high', label: 'High' },
  { value: 'medium', label: 'Medium' },
  { value: 'low', label: 'Low' },
];

export const STATUS_OPTIONS: { value: TicketStatus; label: string }[] = [
  { value: 'new', label: 'New' },
  { value: 'in_progress', label: 'In Progress' },
  { value: 'waiting_customer', label: 'Waiting Customer' },
  { value: 'resolved', label: 'Resolved' },
  { value: 'closed', label: 'Closed' },
];

export const SOURCE_OPTIONS: { value: TicketSource; label: string }[] = [
  { value: 'web_form', label: 'Web Form' },
  { value: 'email', label: 'Email' },
  { value: 'api', label: 'API' },
  { value: 'chat', label: 'Chat' },
  { value: 'phone', label: 'Phone' },
];

export const DEVICE_OPTIONS: { value: DeviceType; label: string }[] = [
  { value: 'desktop', label: 'Desktop' },
  { value: 'mobile', label: 'Mobile' },
  { value: 'tablet', label: 'Tablet' },
];

export function formatLabel(value: string): string {
  return value
    .split('_')
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ');
}
