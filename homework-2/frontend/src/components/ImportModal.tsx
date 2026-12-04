import { type ChangeEvent, type FormEvent, useState } from 'react';
import type { ImportSummary } from '../types/ticket';

interface ImportModalProps {
  importing: boolean;
  summary: ImportSummary | null;
  error: string | null;
  onClose: () => void;
  onImport: (file: File, autoClassify: boolean) => Promise<void>;
}

export function ImportModal({
  importing,
  summary,
  error,
  onClose,
  onImport,
}: ImportModalProps) {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [autoClassify, setAutoClassify] = useState(true);
  const [validationError, setValidationError] = useState<string | null>(null);

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0] ?? null;
    setSelectedFile(file);
    setValidationError(null);
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!selectedFile) {
      setValidationError('Please select a CSV, JSON, or XML file to import.');
      return;
    }
    const lower = selectedFile.name.toLowerCase();
    if (
      !lower.endsWith('.csv') &&
      !lower.endsWith('.json') &&
      !lower.endsWith('.xml')
    ) {
      setValidationError('Unsupported file extension. Choose .csv, .json, or .xml.');
      return;
    }
    setValidationError(null);
    await onImport(selectedFile, autoClassify);
  }

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true">
      <div className="modal modal-md">
        <div className="modal-header">
          <h2>Bulk Import Tickets</h2>
          <button
            type="button"
            className="icon-close"
            onClick={onClose}
            aria-label="Close modal"
          >
            ×
          </button>
        </div>

        <form className="modal-body" onSubmit={handleSubmit}>
          <p className="muted">
            Upload a <strong>CSV</strong>, <strong>JSON</strong>, or{' '}
            <strong>XML</strong> file. Valid records will be imported while invalid
            rows are reported below with exact row numbers.
          </p>

          {(validationError || error) && (
            <div className="alert alert-error">{validationError ?? error}</div>
          )}

          <div className="file-dropzone">
            <label htmlFor="import-file-input" className="file-label">
              {selectedFile ? (
                <>
                  <strong>{selectedFile.name}</strong>
                  <span className="muted">
                    ({(selectedFile.size / 1024).toFixed(1)} KB)
                  </span>
                </>
              ) : (
                <>
                  <strong>Choose a .csv, .json, or .xml file</strong>
                  <span className="muted">
                    Sample files are available in homework-2/demo/
                  </span>
                </>
              )}
            </label>
            <input
              id="import-file-input"
              type="file"
              accept=".csv,.json,.xml,text/csv,application/json,application/xml,text/xml"
              onChange={handleFileChange}
            />
          </div>

          <label className="checkbox-row">
            <input
              type="checkbox"
              checked={autoClassify}
              onChange={(e) => setAutoClassify(e.target.checked)}
            />
            <span>Auto-classify all imported tickets</span>
          </label>

          {summary && (
            <section className="import-summary" aria-label="Import summary">
              <h3>Import Result</h3>
              <div className="summary-kpis">
                <div className="summary-kpi">
                  <span>Total</span>
                  <strong>{summary.total}</strong>
                </div>
                <div className="summary-kpi kpi-success">
                  <span>Successful</span>
                  <strong>{summary.successful}</strong>
                </div>
                <div className="summary-kpi kpi-failed">
                  <span>Failed</span>
                  <strong>{summary.failed}</strong>
                </div>
              </div>

              {summary.errors.length > 0 && (
                <div className="import-errors">
                  <h4>Row Validation Errors ({summary.errors.length})</h4>
                  <ul className="error-list">
                    {summary.errors.map((err, idx) => (
                      <li key={`${err.row}-${err.field}-${idx}`}>
                        <strong>Row {err.row}</strong> — <code>{err.field}</code>:{' '}
                        {err.message}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </section>
          )}

          <div className="modal-footer">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={onClose}
              disabled={importing}
            >
              Close
            </button>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={importing || !selectedFile}
            >
              {importing ? 'Importing...' : 'Upload & Import'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
