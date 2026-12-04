import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ApiError,
  autoClassifyTicket,
  checkHealth,
  createTicket,
  deleteTicket,
  getTicket,
  importTickets,
  listTickets,
  updateTicket,
} from './api/ticketsApi';
import { FilterBar } from './components/FilterBar';
import { ImportModal } from './components/ImportModal';
import { TicketDetailModal } from './components/TicketDetailModal';
import { TicketFormModal } from './components/TicketFormModal';
import { TicketList } from './components/TicketList';
import { Toast, type ToastMessage } from './components/Toast';
import type {
  ImportSummary,
  Ticket,
  TicketCreatePayload,
  TicketFilters,
  TicketUpdatePayload,
} from './types/ticket';

const EMPTY_FILTERS: TicketFilters = {
  category: '',
  priority: '',
  status: '',
  search: '',
};

export default function App() {
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [filters, setFilters] = useState<TicketFilters>(EMPTY_FILTERS);
  const [loading, setLoading] = useState(true);
  const [apiHealthy, setApiHealthy] = useState<boolean | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [selectedTicket, setSelectedTicket] = useState<Ticket | null>(null);
  const [formMode, setFormMode] = useState<'create' | 'edit' | null>(null);
  const [editingTicket, setEditingTicket] = useState<Ticket | null>(null);
  const [formSubmitting, setFormSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const [importOpen, setImportOpen] = useState(false);
  const [importing, setImporting] = useState(false);
  const [importSummary, setImportSummary] = useState<ImportSummary | null>(null);
  const [importError, setImportError] = useState<string | null>(null);

  const [classifyingId, setClassifyingId] = useState<string | null>(null);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const toastIdRef = useRef(1);

  const pushToast = useCallback(
    (type: ToastMessage['type'], text: string) => {
      const id = toastIdRef.current++;
      setToasts((prev) => [...prev, { id, type, text }]);
      window.setTimeout(() => {
        setToasts((prev) => prev.filter((item) => item.id !== id));
      }, 4500);
    },
    []
  );

  const dismissToast = useCallback((id: number) => {
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const fetchTickets = useCallback(async (activeFilters: TicketFilters) => {
    setLoading(true);
    setLoadError(null);
    try {
      const data = await listTickets(activeFilters, 200, 0);
      setTickets(data.items);
      setTotalCount(data.total);
      setApiHealthy(true);
    } catch (err) {
      const message =
        err instanceof Error
          ? err.message
          : 'Failed to load tickets from the API.';
      setLoadError(message);
      setApiHealthy(false);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    checkHealth().then(setApiHealthy);
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      fetchTickets(filters);
    }, 150);
    return () => window.clearTimeout(timer);
  }, [filters, fetchTickets]);

  const kpis = useMemo(() => {
    const urgent = tickets.filter((t) => t.priority === 'urgent').length;
    const open = tickets.filter(
      (t) => t.status === 'new' || t.status === 'in_progress'
    ).length;
    const classified = tickets.filter(
      (t) => t.classification_confidence !== null
    ).length;
    return { urgent, open, classified };
  }, [tickets]);

  async function handleCreateTicket(
    payload: TicketCreatePayload,
    autoClassify: boolean
  ) {
    setFormSubmitting(true);
    setFormError(null);
    try {
      const created = await createTicket(payload, autoClassify);
      setFormMode(null);
      setEditingTicket(null);
      pushToast(
        'success',
        `Ticket "${created.subject}" created (${created.category} / ${created.priority}).`
      );
      await fetchTickets(filters);
    } catch (err) {
      const message =
        err instanceof ApiError || err instanceof Error
          ? err.message
          : 'Failed to create ticket.';
      setFormError(message);
      pushToast('error', message);
    } finally {
      setFormSubmitting(false);
    }
  }

  async function handleUpdateTicket(
    ticketId: string,
    payload: TicketUpdatePayload
  ) {
    setFormSubmitting(true);
    setFormError(null);
    try {
      const updated = await updateTicket(ticketId, payload);
      setFormMode(null);
      setEditingTicket(null);
      if (selectedTicket?.id === updated.id) {
        setSelectedTicket(updated);
      }
      pushToast('success', `Ticket "${updated.subject}" updated.`);
      await fetchTickets(filters);
    } catch (err) {
      const message =
        err instanceof ApiError || err instanceof Error
          ? err.message
          : 'Failed to update ticket.';
      setFormError(message);
      pushToast('error', message);
    } finally {
      setFormSubmitting(false);
    }
  }

  async function handleDeleteTicket(ticket: Ticket) {
    const confirmed = window.confirm(
      `Delete ticket "${ticket.subject}"? This action cannot be undone.`
    );
    if (!confirmed) return;

    try {
      await deleteTicket(ticket.id);
      if (selectedTicket?.id === ticket.id) {
        setSelectedTicket(null);
      }
      pushToast('success', `Ticket "${ticket.subject}" deleted.`);
      await fetchTickets(filters);
    } catch (err) {
      const message =
        err instanceof Error ? err.message : 'Failed to delete ticket.';
      pushToast('error', message);
    }
  }

  async function handleAutoClassify(ticket: Ticket) {
    setClassifyingId(ticket.id);
    try {
      const result = await autoClassifyTicket(ticket.id);
      const refreshed = await getTicket(ticket.id);
      setTickets((prev) =>
        prev.map((item) => (item.id === refreshed.id ? refreshed : item))
      );
      if (selectedTicket?.id === refreshed.id) {
        setSelectedTicket(refreshed);
      }
      pushToast(
        'success',
        `Classified as ${result.category} (${result.priority}, ${Math.round(
          result.confidence * 100
        )}% confidence).`
      );
    } catch (err) {
      const message =
        err instanceof Error ? err.message : 'Auto-classification failed.';
      pushToast('error', message);
    } finally {
      setClassifyingId(null);
    }
  }

  async function handleImport(file: File, autoClassify: boolean) {
    setImporting(true);
    setImportError(null);
    setImportSummary(null);
    try {
      const summary = await importTickets(file, autoClassify);
      setImportSummary(summary);
      pushToast(
        summary.failed > 0 ? 'info' : 'success',
        `Imported ${summary.successful}/${summary.total} tickets (${summary.failed} failed).`
      );
      await fetchTickets(filters);
    } catch (err) {
      const message =
        err instanceof Error ? err.message : 'Bulk import failed.';
      setImportError(message);
      pushToast('error', message);
    } finally {
      setImporting(false);
    }
  }

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="container header-inner">
          <div className="brand">
            <div className="brand-title-row">
              <h1>Intelligent Customer Support System</h1>
              <span
                className={`api-pill ${
                  apiHealthy === true
                    ? 'api-online'
                    : apiHealthy === false
                    ? 'api-offline'
                    : 'api-checking'
                }`}
              >
                <span className="api-dot" />
                {apiHealthy === true
                  ? 'API Connected'
                  : apiHealthy === false
                  ? 'API Offline'
                  : 'Checking API...'}
              </span>
            </div>
            <p className="brand-subtitle">
              Multi-format ticket ingestion, rule-based auto-classification &amp;
              live agent queue
            </p>
          </div>

          <div className="header-actions">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => {
                setImportSummary(null);
                setImportError(null);
                setImportOpen(true);
              }}
            >
              Bulk Import
            </button>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => {
                setFormError(null);
                setEditingTicket(null);
                setFormMode('create');
              }}
            >
              + New Ticket
            </button>
          </div>
        </div>
      </header>

      <main className="container main-content">
        <section className="kpi-grid" aria-label="Queue metrics">
          <div className="card kpi-card">
            <span className="kpi-label">Total Matching</span>
            <strong className="kpi-value">{totalCount}</strong>
          </div>
          <div className="card kpi-card kpi-urgent">
            <span className="kpi-label">Urgent Priority</span>
            <strong className="kpi-value">{kpis.urgent}</strong>
          </div>
          <div className="card kpi-card kpi-open">
            <span className="kpi-label">Open / In Progress</span>
            <strong className="kpi-value">{kpis.open}</strong>
          </div>
          <div className="card kpi-card kpi-classified">
            <span className="kpi-label">Auto-Classified</span>
            <strong className="kpi-value">{kpis.classified}</strong>
          </div>
        </section>

        {loadError && (
          <div className="alert alert-error">
            <strong>Unable to reach API:</strong> {loadError}. Make sure FastAPI
            is running at <code>http://localhost:8000</code>.
          </div>
        )}

        <FilterBar
          filters={filters}
          totalCount={totalCount}
          visibleCount={tickets.length}
          loading={loading}
          onChange={setFilters}
          onReset={() => setFilters(EMPTY_FILTERS)}
          onRefresh={() => fetchTickets(filters)}
        />

        <TicketList
          tickets={tickets}
          loading={loading}
          classifyingId={classifyingId}
          onView={(ticket) => setSelectedTicket(ticket)}
          onEdit={(ticket) => {
            setFormError(null);
            setEditingTicket(ticket);
            setFormMode('edit');
          }}
          onDelete={handleDeleteTicket}
          onAutoClassify={handleAutoClassify}
        />
      </main>

      {formMode && (
        <TicketFormModal
          mode={formMode}
          initialTicket={editingTicket}
          submitting={formSubmitting}
          serverError={formError}
          onClose={() => {
            setFormMode(null);
            setEditingTicket(null);
          }}
          onCreate={handleCreateTicket}
          onUpdate={handleUpdateTicket}
        />
      )}

      {selectedTicket && (
        <TicketDetailModal
          ticket={selectedTicket}
          classifying={classifyingId === selectedTicket.id}
          onClose={() => setSelectedTicket(null)}
          onEdit={(ticket) => {
            setSelectedTicket(null);
            setFormError(null);
            setEditingTicket(ticket);
            setFormMode('edit');
          }}
          onDelete={handleDeleteTicket}
          onAutoClassify={handleAutoClassify}
        />
      )}

      {importOpen && (
        <ImportModal
          importing={importing}
          summary={importSummary}
          error={importError}
          onClose={() => setImportOpen(false)}
          onImport={handleImport}
        />
      )}

      <Toast toasts={toasts} onDismiss={dismissToast} />
    </div>
  );
}
