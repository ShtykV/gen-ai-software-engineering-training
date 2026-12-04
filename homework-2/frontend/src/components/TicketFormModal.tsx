import { type FormEvent, useState } from 'react';
import {
  CATEGORY_OPTIONS,
  DEVICE_OPTIONS,
  PRIORITY_OPTIONS,
  SOURCE_OPTIONS,
  STATUS_OPTIONS,
  type DeviceType,
  type Ticket,
  type TicketCategory,
  type TicketCreatePayload,
  type TicketPriority,
  type TicketSource,
  type TicketStatus,
  type TicketUpdatePayload,
} from '../types/ticket';

interface TicketFormModalProps {
  mode: 'create' | 'edit';
  initialTicket?: Ticket | null;
  submitting: boolean;
  serverError: string | null;
  onClose: () => void;
  onCreate: (payload: TicketCreatePayload, autoClassify: boolean) => Promise<void>;
  onUpdate: (ticketId: string, payload: TicketUpdatePayload) => Promise<void>;
}

interface FormErrors {
  customer_id?: string;
  customer_name?: string;
  customer_email?: string;
  subject?: string;
  description?: string;
}

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function TicketFormModal({
  mode,
  initialTicket,
  submitting,
  serverError,
  onClose,
  onCreate,
  onUpdate,
}: TicketFormModalProps) {
  const [customerId, setCustomerId] = useState(
    initialTicket?.customer_id ?? 'CUST-1001'
  );
  const [customerName, setCustomerName] = useState(
    initialTicket?.customer_name ?? ''
  );
  const [customerEmail, setCustomerEmail] = useState(
    initialTicket?.customer_email ?? ''
  );
  const [subject, setSubject] = useState(initialTicket?.subject ?? '');
  const [description, setDescription] = useState(
    initialTicket?.description ?? ''
  );
  const [category, setCategory] = useState<TicketCategory>(
    initialTicket?.category ?? 'other'
  );
  const [priority, setPriority] = useState<TicketPriority>(
    initialTicket?.priority ?? 'medium'
  );
  const [status, setStatus] = useState<TicketStatus>(
    initialTicket?.status ?? 'new'
  );
  const [assignedTo, setAssignedTo] = useState(
    initialTicket?.assigned_to ?? ''
  );
  const [tagsInput, setTagsInput] = useState(
    initialTicket?.tags.join(', ') ?? ''
  );
  const [source, setSource] = useState<TicketSource>(
    initialTicket?.metadata.source ?? 'web_form'
  );
  const [browser, setBrowser] = useState(
    initialTicket?.metadata.browser ?? 'Chrome'
  );
  const [deviceType, setDeviceType] = useState<DeviceType>(
    initialTicket?.metadata.device_type ?? 'desktop'
  );
  const [autoClassify, setAutoClassify] = useState(mode === 'create');
  const [errors, setErrors] = useState<FormErrors>({});

  function validate(): FormErrors {
    const next: FormErrors = {};
    if (!customerId.trim()) {
      next.customer_id = 'Customer ID is required.';
    }
    if (!customerName.trim()) {
      next.customer_name = 'Customer name is required.';
    }
    if (!EMAIL_REGEX.test(customerEmail.trim())) {
      next.customer_email = 'Enter a valid email address.';
    }
    const trimmedSubject = subject.trim();
    if (trimmedSubject.length < 1 || trimmedSubject.length > 200) {
      next.subject = 'Subject must be between 1 and 200 non-whitespace characters.';
    }
    const trimmedDescription = description.trim();
    if (trimmedDescription.length < 10 || trimmedDescription.length > 2000) {
      next.description =
        'Description must be between 10 and 2000 non-whitespace characters.';
    }
    return next;
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const validationErrors = validate();
    setErrors(validationErrors);
    if (Object.keys(validationErrors).length > 0) return;

    const tags = tagsInput
      .split(',')
      .map((t) => t.trim())
      .filter(Boolean);

    const metadata = {
      source,
      browser: browser.trim() || 'Unknown',
      device_type: deviceType,
    };

    if (mode === 'create') {
      const payload: TicketCreatePayload = {
        customer_id: customerId.trim(),
        customer_name: customerName.trim(),
        customer_email: customerEmail.trim(),
        subject: subject.trim(),
        description: description.trim(),
        category: autoClassify ? undefined : category,
        priority: autoClassify ? undefined : priority,
        status,
        assigned_to: assignedTo.trim() || null,
        tags,
        metadata,
        auto_classify: autoClassify,
      };
      await onCreate(payload, autoClassify);
    } else if (initialTicket) {
      const payload: TicketUpdatePayload = {
        customer_id: customerId.trim(),
        customer_name: customerName.trim(),
        customer_email: customerEmail.trim(),
        subject: subject.trim(),
        description: description.trim(),
        category,
        priority,
        status,
        assigned_to: assignedTo.trim() || null,
        tags,
        metadata,
      };
      await onUpdate(initialTicket.id, payload);
    }
  }

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true">
      <div className="modal modal-lg">
        <div className="modal-header">
          <h2>{mode === 'create' ? 'Create Support Ticket' : 'Edit Support Ticket'}</h2>
          <button
            type="button"
            className="icon-close"
            onClick={onClose}
            aria-label="Close modal"
          >
            ×
          </button>
        </div>

        <form className="modal-body" onSubmit={handleSubmit} noValidate>
          {serverError && <div className="alert alert-error">{serverError}</div>}

          <div className="form-grid-3">
            <div className="form-field">
              <label htmlFor="customer-id">Customer ID *</label>
              <input
                id="customer-id"
                type="text"
                value={customerId}
                onChange={(e) => setCustomerId(e.target.value)}
                required
              />
              {errors.customer_id && (
                <span className="field-error">{errors.customer_id}</span>
              )}
            </div>

            <div className="form-field">
              <label htmlFor="customer-name">Customer Name *</label>
              <input
                id="customer-name"
                type="text"
                placeholder="Jane Doe"
                value={customerName}
                onChange={(e) => setCustomerName(e.target.value)}
                required
              />
              {errors.customer_name && (
                <span className="field-error">{errors.customer_name}</span>
              )}
            </div>

            <div className="form-field">
              <label htmlFor="customer-email">Customer Email *</label>
              <input
                id="customer-email"
                type="email"
                placeholder="jane@example.com"
                value={customerEmail}
                onChange={(e) => setCustomerEmail(e.target.value)}
                required
              />
              {errors.customer_email && (
                <span className="field-error">{errors.customer_email}</span>
              )}
            </div>
          </div>

          <div className="form-field">
            <label htmlFor="ticket-subject">
              Subject * <span className="char-hint">({subject.trim().length}/200)</span>
            </label>
            <input
              id="ticket-subject"
              type="text"
              maxLength={200}
              placeholder="Concise summary of the issue"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              required
            />
            {errors.subject && (
              <span className="field-error">{errors.subject}</span>
            )}
          </div>

          <div className="form-field">
            <label htmlFor="ticket-description">
              Description *{' '}
              <span className="char-hint">
                ({description.trim().length}/2000, min 10)
              </span>
            </label>
            <textarea
              id="ticket-description"
              rows={4}
              maxLength={2000}
              placeholder="Detailed description of the problem, error messages, or request..."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              required
            />
            {errors.description && (
              <span className="field-error">{errors.description}</span>
            )}
          </div>

          {mode === 'create' && (
            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={autoClassify}
                onChange={(e) => setAutoClassify(e.target.checked)}
              />
              <span>
                <strong>Auto-classify</strong> category and priority on creation
                using rule-based classifier
              </span>
            </label>
          )}

          <div className="form-grid-3">
            <div className="form-field">
              <label htmlFor="ticket-category">Category</label>
              <select
                id="ticket-category"
                value={category}
                disabled={mode === 'create' && autoClassify}
                onChange={(e) => setCategory(e.target.value as TicketCategory)}
              >
                {CATEGORY_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-field">
              <label htmlFor="ticket-priority">Priority</label>
              <select
                id="ticket-priority"
                value={priority}
                disabled={mode === 'create' && autoClassify}
                onChange={(e) => setPriority(e.target.value as TicketPriority)}
              >
                {PRIORITY_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-field">
              <label htmlFor="ticket-status">Status</label>
              <select
                id="ticket-status"
                value={status}
                onChange={(e) => setStatus(e.target.value as TicketStatus)}
              >
                {STATUS_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="form-grid-2">
            <div className="form-field">
              <label htmlFor="ticket-assigned">Assigned To</label>
              <input
                id="ticket-assigned"
                type="text"
                placeholder="e.g. agent_alex"
                value={assignedTo}
                onChange={(e) => setAssignedTo(e.target.value)}
              />
            </div>

            <div className="form-field">
              <label htmlFor="ticket-tags">Tags (comma-separated)</label>
              <input
                id="ticket-tags"
                type="text"
                placeholder="login, 2fa, urgent"
                value={tagsInput}
                onChange={(e) => setTagsInput(e.target.value)}
              />
            </div>
          </div>

          <fieldset className="metadata-fieldset">
            <legend>Client Metadata</legend>
            <div className="form-grid-3">
              <div className="form-field">
                <label htmlFor="meta-source">Source</label>
                <select
                  id="meta-source"
                  value={source}
                  onChange={(e) => setSource(e.target.value as TicketSource)}
                >
                  {SOURCE_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>

              <div className="form-field">
                <label htmlFor="meta-browser">Browser</label>
                <input
                  id="meta-browser"
                  type="text"
                  value={browser}
                  onChange={(e) => setBrowser(e.target.value)}
                />
              </div>

              <div className="form-field">
                <label htmlFor="meta-device">Device Type</label>
                <select
                  id="meta-device"
                  value={deviceType}
                  onChange={(e) => setDeviceType(e.target.value as DeviceType)}
                >
                  {DEVICE_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>
          </fieldset>

          <div className="modal-footer">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={onClose}
              disabled={submitting}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={submitting}
            >
              {submitting
                ? 'Saving...'
                : mode === 'create'
                ? 'Create Ticket'
                : 'Save Changes'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
