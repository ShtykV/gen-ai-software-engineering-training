import {
  CATEGORY_OPTIONS,
  PRIORITY_OPTIONS,
  STATUS_OPTIONS,
  type TicketCategory,
  type TicketFilters,
  type TicketPriority,
  type TicketStatus,
} from '../types/ticket';

interface FilterBarProps {
  filters: TicketFilters;
  totalCount: number;
  visibleCount: number;
  loading: boolean;
  onChange: (next: TicketFilters) => void;
  onReset: () => void;
  onRefresh: () => void;
}

export function FilterBar({
  filters,
  totalCount,
  visibleCount,
  loading,
  onChange,
  onReset,
  onRefresh,
}: FilterBarProps) {
  const hasActiveFilters = Boolean(
    filters.category || filters.priority || filters.status || filters.search.trim()
  );

  return (
    <section className="filter-bar card" aria-label="Ticket filters">
      <div className="filter-grid">
        <div className="filter-field filter-search">
          <label htmlFor="filter-search">Search</label>
          <input
            id="filter-search"
            type="search"
            placeholder="Subject, description, customer..."
            value={filters.search}
            onChange={(e) => onChange({ ...filters, search: e.target.value })}
          />
        </div>

        <div className="filter-field">
          <label htmlFor="filter-category">Category</label>
          <select
            id="filter-category"
            value={filters.category}
            onChange={(e) =>
              onChange({
                ...filters,
                category: e.target.value as TicketCategory | '',
              })
            }
          >
            <option value="">All Categories</option>
            {CATEGORY_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div className="filter-field">
          <label htmlFor="filter-priority">Priority</label>
          <select
            id="filter-priority"
            value={filters.priority}
            onChange={(e) =>
              onChange({
                ...filters,
                priority: e.target.value as TicketPriority | '',
              })
            }
          >
            <option value="">All Priorities</option>
            {PRIORITY_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div className="filter-field">
          <label htmlFor="filter-status">Status</label>
          <select
            id="filter-status"
            value={filters.status}
            onChange={(e) =>
              onChange({
                ...filters,
                status: e.target.value as TicketStatus | '',
              })
            }
          >
            <option value="">All Statuses</option>
            {STATUS_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="filter-footer">
        <span className="filter-count">
          Showing <strong>{visibleCount}</strong> of <strong>{totalCount}</strong>{' '}
          tickets
        </span>
        <div className="filter-actions">
          {hasActiveFilters && (
            <button type="button" className="btn btn-ghost" onClick={onReset}>
              Clear Filters
            </button>
          )}
          <button
            type="button"
            className="btn btn-secondary"
            onClick={onRefresh}
            disabled={loading}
          >
            {loading ? 'Refreshing...' : 'Refresh'}
          </button>
        </div>
      </div>
    </section>
  );
}
