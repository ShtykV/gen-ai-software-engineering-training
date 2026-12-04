import { formatLabel, type Ticket } from '../types/ticket';

interface TicketDetailModalProps {
  ticket: Ticket;
  classifying: boolean;
  onClose: () => void;
  onEdit: (ticket: Ticket) => void;
  onDelete: (ticket: Ticket) => void;
  onAutoClassify: (ticket: Ticket) => void;
}

function formatFullDate(iso: string | null): string {
  if (!iso) return '—';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString();
}

export function TicketDetailModal({
  ticket,
  classifying,
  onClose,
  onEdit,
  onDelete,
  onAutoClassify,
}: TicketDetailModalProps) {
  const confidencePct =
    ticket.classification_confidence !== null
      ? Math.round(ticket.classification_confidence * 100)
      : null;

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true">
      <div className="modal modal-lg">
        <div className="modal-header">
          <div>
            <span className="ticket-id-pill">ID: {ticket.id}</span>
            <h2>{ticket.subject}</h2>
          </div>
          <button
            type="button"
            className="icon-close"
            onClick={onClose}
            aria-label="Close modal"
          >
            ×
          </button>
        </div>

        <div className="modal-body detail-body">
          <div className="detail-badges">
            <span className={`badge badge-category cat-${ticket.category}`}>
              {formatLabel(ticket.category)}
            </span>
            <span className={`badge badge-priority prio-${ticket.priority}`}>
              {formatLabel(ticket.priority)}
            </span>
            <span className={`badge badge-status status-${ticket.status}`}>
              {formatLabel(ticket.status)}
            </span>
            {ticket.classification_overridden && (
              <span className="badge badge-override">Manual Override</span>
            )}
          </div>

          <section className="detail-section">
            <h3>Description</h3>
            <p className="detail-description">{ticket.description}</p>
          </section>

          <section className="classification-card">
            <div className="classification-header">
              <h3>Auto-Classification Analysis</h3>
              <button
                type="button"
                className="btn btn-sm btn-primary"
                onClick={() => onAutoClassify(ticket)}
                disabled={classifying}
              >
                {classifying ? 'Classifying...' : 'Run Auto-Classify'}
              </button>
            </div>

            {confidencePct !== null ? (
              <div className="classification-content">
                <div className="confidence-row">
                  <span>Confidence Score</span>
                  <strong>{confidencePct}%</strong>
                </div>
                <div className="confidence-track" aria-hidden="true">
                  <div
                    className="confidence-fill"
                    style={{ width: `${confidencePct}%` }}
                  />
                </div>

                {ticket.classification_reasoning && (
                  <p className="classification-reasoning">
                    {ticket.classification_reasoning}
                  </p>
                )}

                {ticket.classification_keywords.length > 0 && (
                  <div className="keyword-chips">
                    <span className="muted">Matched keywords:</span>
                    {ticket.classification_keywords.map((kw) => (
                      <span key={kw} className="chip">
                        {kw}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <p className="muted">
                This ticket has not been auto-classified yet. Click{' '}
                <strong>Run Auto-Classify</strong> to evaluate category, priority,
                and confidence.
              </p>
            )}
          </section>

          <div className="detail-grid-2">
            <section className="detail-box">
              <h3>Customer &amp; Assignment</h3>
              <dl className="meta-list">
                <dt>Customer</dt>
                <dd>{ticket.customer_name}</dd>
                <dt>Email</dt>
                <dd>{ticket.customer_email}</dd>
                <dt>Customer ID</dt>
                <dd>{ticket.customer_id}</dd>
                <dt>Assigned To</dt>
                <dd>{ticket.assigned_to ?? 'Unassigned'}</dd>
              </dl>
            </section>

            <section className="detail-box">
              <h3>Metadata &amp; Timestamps</h3>
              <dl className="meta-list">
                <dt>Source</dt>
                <dd>{formatLabel(ticket.metadata.source)}</dd>
                <dt>Browser</dt>
                <dd>{ticket.metadata.browser}</dd>
                <dt>Device</dt>
                <dd>{formatLabel(ticket.metadata.device_type)}</dd>
                <dt>Created</dt>
                <dd>{formatFullDate(ticket.created_at)}</dd>
                <dt>Updated</dt>
                <dd>{formatFullDate(ticket.updated_at)}</dd>
                <dt>Resolved</dt>
                <dd>{formatFullDate(ticket.resolved_at)}</dd>
              </dl>
            </section>
          </div>

          {ticket.tags.length > 0 && (
            <section className="detail-section">
              <h3>Tags</h3>
              <div className="keyword-chips">
                {ticket.tags.map((tag) => (
                  <span key={tag} className="chip chip-tag">
                    #{tag}
                  </span>
                ))}
              </div>
            </section>
          )}
        </div>

        <div className="modal-footer">
          <button
            type="button"
            className="btn btn-danger-outline"
            onClick={() => onDelete(ticket)}
          >
            Delete Ticket
          </button>
          <div className="footer-right">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => onEdit(ticket)}
            >
              Edit Ticket
            </button>
            <button type="button" className="btn btn-primary" onClick={onClose}>
              Close
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
