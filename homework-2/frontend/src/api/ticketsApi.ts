import type {
  ClassificationResult,
  ImportSummary,
  Ticket,
  TicketCreatePayload,
  TicketFilters,
  TicketListResponse,
  TicketUpdatePayload,
} from '../types/ticket';

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'
).replace(/\/+$/, '');

export class ApiError extends Error {
  status: number;
  details?: Array<{ loc?: (string | number)[]; msg?: string }>;

  constructor(
    message: string,
    status: number,
    details?: Array<{ loc?: (string | number)[]; msg?: string }>
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.details = details;
  }
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (response.status === 204) {
    return undefined as T;
  }

  let body: unknown = null;
  const contentType = response.headers.get('content-type') ?? '';
  if (contentType.includes('application/json')) {
    body = await response.json();
  } else {
    const text = await response.text();
    body = text ? { detail: text } : null;
  }

  if (!response.ok) {
    const payload = (body ?? {}) as {
      detail?: string;
      error?: string;
      details?: Array<{ loc?: (string | number)[]; msg?: string }>;
    };

    let message =
      payload.detail ||
      payload.error ||
      `Request failed with HTTP ${response.status}`;

    if (Array.isArray(payload.details) && payload.details.length > 0) {
      const formatted = payload.details
        .map((item) => {
          const field = item.loc ? item.loc.slice(1).join('.') : 'field';
          return `${field}: ${item.msg ?? 'invalid value'}`;
        })
        .join('; ');
      message = `${message} (${formatted})`;
    }

    throw new ApiError(message, response.status, payload.details);
  }

  return body as T;
}

export async function checkHealth(): Promise<boolean> {
  try {
    const response = await fetch(`${API_BASE_URL}/health`);
    if (!response.ok) return false;
    const data = (await response.json()) as { status?: string };
    return data.status === 'ok';
  } catch {
    return false;
  }
}

export async function listTickets(
  filters: Partial<TicketFilters> = {},
  limit = 100,
  offset = 0
): Promise<TicketListResponse> {
  const params = new URLSearchParams();
  if (filters.category) params.set('category', filters.category);
  if (filters.priority) params.set('priority', filters.priority);
  if (filters.status) params.set('status', filters.status);
  if (filters.search && filters.search.trim()) {
    params.set('search', filters.search.trim());
  }
  params.set('limit', String(limit));
  params.set('offset', String(offset));

  const response = await fetch(`${API_BASE_URL}/tickets?${params.toString()}`);
  return handleResponse<TicketListResponse>(response);
}

export async function getTicket(ticketId: string): Promise<Ticket> {
  const response = await fetch(
    `${API_BASE_URL}/tickets/${encodeURIComponent(ticketId)}`
  );
  return handleResponse<Ticket>(response);
}

export async function createTicket(
  payload: TicketCreatePayload,
  autoClassify = false
): Promise<Ticket> {
  const query = autoClassify ? '?auto_classify=true' : '';
  const response = await fetch(`${API_BASE_URL}/tickets${query}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return handleResponse<Ticket>(response);
}

export async function updateTicket(
  ticketId: string,
  payload: TicketUpdatePayload
): Promise<Ticket> {
  const response = await fetch(
    `${API_BASE_URL}/tickets/${encodeURIComponent(ticketId)}`,
    {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }
  );
  return handleResponse<Ticket>(response);
}

export async function deleteTicket(ticketId: string): Promise<void> {
  const response = await fetch(
    `${API_BASE_URL}/tickets/${encodeURIComponent(ticketId)}`,
    {
      method: 'DELETE',
    }
  );
  await handleResponse<void>(response);
}

export async function autoClassifyTicket(
  ticketId: string
): Promise<ClassificationResult> {
  const response = await fetch(
    `${API_BASE_URL}/tickets/${encodeURIComponent(ticketId)}/auto-classify`,
    {
      method: 'POST',
    }
  );
  return handleResponse<ClassificationResult>(response);
}

export async function importTickets(
  file: File,
  autoClassify = true
): Promise<ImportSummary> {
  const formData = new FormData();
  formData.append('file', file);
  const query = autoClassify ? '?auto_classify=true' : '?auto_classify=false';

  const response = await fetch(`${API_BASE_URL}/tickets/import${query}`, {
    method: 'POST',
    body: formData,
  });
  return handleResponse<ImportSummary>(response);
}
