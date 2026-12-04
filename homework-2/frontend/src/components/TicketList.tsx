import { formatLabel, type Ticket } from '../types/ticket';

interface TicketListProps {
  tickets: Ticket[];
  loading: boolean;
  classifyingId: string | null;
  onView: (ticket: Ticket) => void;
  onEdit: (ticket: Ticket) => void;
  onDelete: (ticket: Ticket) => void;
  onAutoClassify: (ticket: Ticket) => void;
}

function formatDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function TicketList({
  tickets,
  loading,
  classifyingId,
  onView,
  onEdit,
  onDelete,
  onAutoClassify,
}: TicketListProps) {
  if (loading && tickets.length === 0) {
    return (
      <div className="card empty-state">
        <p className="empty-title">Loading tickets from API...</p>
      </div>
    );
  }

  if (tickets.length === 0) {
    return (
      <div className="card empty-state">
        <p className="empty-title">No tickets found</p>
        <p className="empty-subtitle">
          Create a new ticket, adjust your filters, or bulk import CSV / JSON / XML
          sample tickets to get started.
        </p>
      </div>
    );
  }

  return (
    <section className="ticket-list-section" aria-label="Support tickets">
      {/* Desktop Table */}
      <div className="card table-wrapper desktop-only">
        <table className="ticket-table">
          <thead>
            <tr>
              <th>Subject &amp; Customer</th>
              <th>Category</th>
              <th>Priority</th>
              <th>Status</th>
              <th>Confidence</th>
              <th>Updated</th>
              <th className="actions-col">Actions</th>
            </tr>
          </thead>
          <tbody>
            {tickets.map((ticket) => {
              const isClassifying = classifyingId === ticket.id;
              return (
                <tr key={ticket.id}>
                  <td>
                    <button
                      type="button"
                      className="subject-link"
                      onClick={() => onView(ticket)}
                    >
                      {ticket.subject}
                    </button>
                    <div className="customer-meta">
                      <span>{ticket.customer_name}</span>
                      <span className="dot">•</span>
                      <span>{ticket.customer_email}</span>
                      {ticket.assigned_to && (
                        <>
                          <span className="dot">•</span>
                          <span className="assignee-chip">
                            @{ticket.assigned_to}
                          </span>
                        </>
                      )}
                    </div>
                  </td>
                  <td>
                    <span className={`badge badge-category cat-${ticket.category}`}>
                      {formatLabel(ticket.category)}
                    </span>
                  </td>
                  <td>
                    <span className={`badge badge-priority prio-${ticket.priority}`}>
                      {formatLabel(ticket.priority)}
                    </span>
                  </td>
                  <td>
                    <span className={`badge badge-status status-${ticket.status}`}>
                      {formatLabel(ticket.status)}
                    </span>
                  </td>
                  <td>
                    {ticket.classification_confidence !== null ? (
                      <div className="confidence-cell">
                        <span className="confidence-value">
                          {Math.round(ticket.classification_confidence * 100)}%
                        </span>
                        {ticket.classification_overridden && (
                          <span
                            className="override-tag"
                            title="Manually overridden"
                          >
                            Manual
                          </span>
                        )}
                      </div>
                    ) : (
                      <span className="muted">—</span>
                    )}
                  </td>
                  <td className="date-cell">{formatDate(ticket.updated_at)}</td>
                  <td className="actions-col">
                    <div className="row-actions">
                      <button
                        type="button"
                        className="btn btn-sm btn-ghost"
                        onClick={() => onView(ticket)}
                      >
                        View
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm btn-ghost"
                        onClick={() => onEdit(ticket)}
                      >
                        Edit
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm btn-accent-outline"
                        onClick={() => onAutoClassify(ticket)}
                        disabled={isClassifying}
                      >
                        {isClassifying ? 'Classifying...' : 'Classify'}
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm btn-danger-outline"
                        onClick={() => onDelete(ticket)}
                      >
                        Delete
                      </button>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Mobile Cards */}
      <div className="mobile-cards mobile-only">
        {tickets.map((ticket) => {
          const isClassifying = classifyingId === ticket.id;
          return (
            <article key={ticket.id} className="card mobile-ticket-card">
              <div className="mobile-card-header">
                <button
                  type="button"
                  className="subject-link"
                  onClick={() => onView(ticket)}
                >
                  {ticket.subject}
                </button>
                <span className={`badge badge-priority prio-${ticket.priority}`}>
                  {formatLabel(ticket.priority)}
                </span>
              </div>

              <div className="customer-meta">
                <span>{ticket.customer_name}</span>
                <span className="dot">•</span>
                <span>{ticket.customer_email}</span>
              </div>

              <div className="mobile-badges">
                <span className={`badge badge-category cat-${ticket.category}`}>
                  {formatLabel(ticket.category)}
                </span>
                <span className={`badge badge-status status-${ticket.status}`}>
                  {formatLabel(ticket.status)}
                </span>
                {ticket.classification_confidence !== null && (
                  <span className="badge badge-neutral">
                    {Math.round(ticket.classification_confidence * 100)}% conf.
                  </span>
                )}
              </div>

              <div className="mobile-card-actions">
                <button
                  type="button"
                  className="btn btn-sm btn-secondary"
                  onClick={() => onView(ticket)}
                >
                  Details
                </button>
                <button
                  type="button"
                  className="btn btn-sm btn-secondary"
                  onClick={() => onEdit(ticket)}
                >
                  Edit
                </button>
                <button
                  type="button"
                  className="btn btn-sm btn-accent-outline"
                  onClick={() => onAutoClassify(ticket)}
                  disabled={isClassifying}
                >
                  {isClassifying ? '...' : 'Classify'}
                </button>
                <button
                  type="button"
                  className="btn btn-sm btn-danger-outline"
                  onClick={() => onDelete(ticket)}
                >
                  Delete
                </button>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
