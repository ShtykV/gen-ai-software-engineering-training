# QA Testing Guide — Intelligent Customer Support System

> **Scope:** Quality assurance strategy, automated test suite inventory, execution commands, fixtures, manual verification checklist, performance benchmarks, and troubleshooting for Homework 2 (`homework-2/`).

---

## 1. Testing Strategy & Test Pyramid

The test suite follows a layered test pyramid designed to validate domain rules fast at the bottom, verify multi-format ingestion and HTTP contracts in the middle, and confirm end-to-end persistence, concurrency, and latency budgets at the top.

- **Verified Suite Totals:** **78 passing tests** across **8 test files**, achieving **97.32% total coverage** on `src/` (708 statements, 19 missed), exceeding the **85%** CI/QA coverage gate.
- **Isolation Guarantee:** Every API and repository test provisions an ephemeral SQLite database under pytest's `tmp_path`, ensuring zero cross-test state leakage.

```mermaid
flowchart TB
    PERF["Performance & Benchmarks — test_performance.py (5 tests)"]
    INTEG["Integration & Concurrency — test_integration.py (5 tests)"]
    API["API Contract & Error Handling — test_ticket_api.py (15 tests)"]
    IMP["Importers & Parsers — CSV (7), JSON (6), XML (6) (19 tests)"]
    UNIT["Unit Tests — Models (13) & Classifier/Repo (21) (34 tests)"]

    PERF --> INTEG --> API --> IMP --> UNIT
```

---

## 2. Test Suite Inventory

| Test File | Test Count | Layer / Scope | Key Scenarios & Edge Cases Covered |
| --- | ---: | --- | --- |
| `tests/test_ticket_model.py` | 13 | Unit — Pydantic Models & Settings | Default field values; email validation; `subject` (1–200 chars) & `description` (10–2000 chars) bounds and whitespace rejection; `category`, `priority`, and `status` enum validation; `metadata` (`source`, `browser`, `device_type`) validation; `tags` trimming & deduplication; partial `TicketUpdate` validation; blank `customer_id`/`customer_name` rejection; `ClassificationResult` confidence bounds (`0.0–1.0`) & `ImportSummary`; `TICKETS_DB_PATH` env override. |
| `tests/test_categorization.py` | 21 | Unit — Classifier, DB WAL & Repository | All 6 categories (`account_access`, `technical_issue`, `billing_question`, `feature_request`, `bug_report`, `other` fallback); all 4 priority tiers (`urgent`, `high`, `medium` default, `low` via parametrized cases); confidence bounds (`0.30–0.99`), keyword deduplication, non-empty reasoning, and `INFO` logging; subject-over-description weighting (`2.0` vs `1.0`); SQLite `WAL`, `busy_timeout=5000`, and `foreign_keys=1` pragmas; repository CRUD, multi-filter listing, `classification_logs` creation, and `ON DELETE CASCADE`. |
| `tests/test_import_csv.py` | 7 | Importer — CSV & Format Detection | 50-row `demo/sample_tickets.csv` across all 6 categories and 4 priorities; UTF-8 BOM + blank line skipping with accurate source row numbers; partial valid/invalid row reporting (`demo/invalid_tickets.csv`); missing required CSV header rejection; empty/header-only CSV rejection; flattened `tags` (`;` / `,` delimiters) and `metadata` fields; `detect_format` and `parse_tickets` dispatch & unsupported format errors. |
| `tests/test_import_json.py` | 6 | Importer — JSON | 20-ticket `demo/sample_tickets.json` parsing; wrapped `{"tickets": [...]}` object format using `tests/fixtures/valid_small.json`; malformed syntax & blank input errors; partial validation errors on `demo/invalid_tickets.json` with 1-based record numbers; empty arrays & invalid root object rejection; non-object element handling alongside valid sibling items. |
| `tests/test_import_xml.py` | 6 | Importer — XML & XXE Security | 30-ticket `demo/sample_tickets.xml` parsing; malformed & empty XML rejection; missing `<ticket>` children rejection; partial validation errors on `demo/invalid_tickets.xml`; `defusedxml` XXE (`<!DOCTYPE>` / `<!ENTITY>`) rejection; minimal XML fields with inline `<tags>` and default metadata fallback. |
| `tests/test_ticket_api.py` | 15 | API Contract — FastAPI Endpoints | `GET /health`; `POST /tickets` default (`other`/`medium`) and `?auto_classify=true`; `400 Validation Error` payload with `details` list; `GET /tickets/{id}` (`200` and `404`); `GET /tickets` combined filters (`category`, `priority`, `status`, `assigned_to`, `search`); `PUT /tickets/{id}` manual override (`classification_overridden=true`), `resolved_at` set on resolve and cleared on reopen, and `404`; `DELETE /tickets/{id}` (`204` then `404`); `POST /tickets/{id}/auto-classify` reset behavior, `?force=false` guard, and `404`; `POST /tickets/import` for CSV/JSON/XML multipart uploads, partial failure (`200` with `errors`), malformed/unsupported (`400`), and raw JSON body (`?format=json`). |
| `tests/test_integration.py` | 5 | Integration & Concurrency | Full lifecycle (`create -> get -> auto-classify -> manual override -> resolve -> reopen -> delete -> 404`); 50-ticket CSV bulk import with `auto_classify=true` verifying persisted confidence/reasoning and `classification_logs` (`triggered_by="bulk_import"`); 28 concurrent create/list/classify/update operations across 25 worker threads against WAL SQLite with zero lock errors; combined multi-dataset (`20 JSON + 30 XML`) filtering; `classification_logs` audit trail and `ON DELETE CASCADE` on ticket deletion. |
| `tests/test_performance.py` | 5 | Performance Benchmarks | Single ticket create latency (`< 50 ms` avg over 20 runs); 50-ticket CSV bulk import with `auto_classify=true` (`< 2,000 ms`); list & filter over 100 tickets (`< 100 ms`); classifier throughput for 100 tickets (`< 500 ms`); 30 concurrent mixed `GET`/`POST` requests across 15 worker threads (`< 3,000 ms`). |
| **Total** | **78** | **All Layers** | **97.32% coverage on `src/` (708 statements, 19 missed)** |

---

## 3. How to Run Tests

All backend commands below assume your current working directory is `homework-2/`. `pytest.ini` configures `pythonpath = .` and `testpaths = tests`, so no manual `PYTHONPATH` export is required.

### Prerequisites

- **Python 3.11+** with dependencies from `requirements.txt` (`fastapi`, `uvicorn[standard]`, `pydantic[email]`, `python-multipart`, `defusedxml`, `pytest`, `pytest-cov`, `httpx`).
- **Node.js 18+ & npm** (only required for frontend TypeScript/Vite build verification).

#### Environment Setup

**Windows (PowerShell):**

```powershell
cd homework-2
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux (bash/zsh):**

```bash
cd homework-2
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Full Suite with Coverage Gate (85% Minimum)

```bash
pytest --cov=src --cov-report=term-missing --cov-fail-under=85
```

### Run a Single Test File

```bash
pytest tests/test_ticket_api.py -v
```

### Filter Tests by Keyword (`-k`)

```bash
pytest -k "auto_classify" -v
```

### Run Performance Benchmarks (Print Measured Timings)

```bash
pytest tests/test_performance.py -s -v
```

### Frontend TypeScript & Vite Build Verification

Run from `homework-2/frontend/`:

**Windows (PowerShell) & macOS / Linux:**

```bash
cd frontend
npm install
npm run build
```

`npm run build` executes `tsc && vite build` to verify strict TypeScript type-checking and production bundle compilation.

---

## 4. Sample Test Data & Fixtures Locations

| Path (relative to `homework-2/`) | Records | Purpose | Used By |
| --- | --- | --- | --- |
| `demo/sample_tickets.csv` | 50 rows | Realistic valid CSV dataset covering all 6 categories & 4 priorities | `test_import_csv.py`, `test_ticket_api.py`, `test_integration.py`, `test_performance.py`, manual QA |
| `demo/sample_tickets.json` | 20 tickets | Valid JSON array dataset with nested `tags` and `metadata` | `test_import_json.py`, `test_ticket_api.py`, `test_integration.py`, `test_performance.py`, manual QA |
| `demo/sample_tickets.xml` | 30 tickets | Valid `<tickets><ticket>...</ticket></tickets>` XML dataset | `test_import_xml.py`, `test_ticket_api.py`, `test_integration.py`, `test_performance.py`, manual QA |
| `demo/invalid_tickets.csv` | 4 rows (1 valid, 3 invalid) | Partial-failure CSV (bad email, short description, invalid category enum) | `test_import_csv.py`, `test_ticket_api.py`, manual QA |
| `demo/invalid_tickets.json` | 3 tickets (1 valid, 2 invalid) | Partial-failure JSON (bad email, blank whitespace subject) | `test_import_json.py`, manual QA |
| `demo/invalid_tickets.xml` | 3 tickets (1 valid, 2 invalid) | Partial-failure XML (bad email, unsupported priority enum) | `test_import_xml.py`, manual QA |
| `tests/fixtures/valid_small.csv` | 3 rows | Lightweight valid CSV unit/smoke fixture | Manual smoke tests & small parser checks |
| `tests/fixtures/valid_small.json` | 3 tickets | Lightweight valid JSON fixture (also tested wrapped as `{"tickets": ...}`) | `test_import_json.py` |
| `tests/fixtures/valid_small.xml` | 3 tickets | Lightweight valid XML fixture | Manual smoke tests & small parser checks |
| `tests/fixtures/invalid_mixed.csv` | 4 rows (1 valid, 3 invalid) | Mixed valid/invalid CSV regression fixture | Regression verification |
| `tests/fixtures/invalid_mixed.json` | 3 tickets (1 valid, 2 invalid) | Mixed valid/invalid JSON regression fixture | Regression verification |
| `tests/fixtures/invalid_mixed.xml` | 3 tickets (1 valid, 2 invalid) | Mixed valid/invalid XML regression fixture | Regression verification |

---

## 5. Manual Testing Checklist

Use this checklist before releasing or submitting changes. Start the backend (`uvicorn src.main:app --reload`) and frontend (`cd frontend && npm run dev`) or open the served Swagger docs at `/docs`.

### API CRUD & Validation (`400` / `404`)

- [ ] `GET /health` returns HTTP `200` with `{"status": "ok"}`.
- [ ] `POST /tickets` with valid payload and default query returns HTTP `201`, defaults `category="other"`, `priority="medium"`, `status="new"`, `resolved_at=null`, and `classification_overridden=false`.
- [ ] `POST /tickets?auto_classify=true` returns HTTP `201` with populated `classification_confidence` (`0.30–0.99`), `classification_reasoning`, and `classification_keywords`.
- [ ] `POST /tickets` with invalid email, blank `subject`, or `< 10` char `description` returns HTTP `400` with `{"error": "Validation Error", "details": [...]}`.
- [ ] `GET /tickets` supports filtering by `category`, `priority`, `status`, `assigned_to`, and free-text `search` together.
- [ ] `GET /tickets/{id}` returns `200` for an existing ticket and `404` for an unknown ID.
- [ ] `PUT /tickets/{id}` updates fields; changing `status` to `"resolved"` sets `resolved_at`, and reopening to `"in_progress"` clears `resolved_at` back to `null`.
- [ ] `PUT /tickets/non-existent-id` returns `404`.
- [ ] `DELETE /tickets/{id}` returns `204`, and a subsequent `GET` or `DELETE` for the same ID returns `404`.

### Bulk Import (CSV / JSON / XML) & Partial Failure

- [ ] Uploading `demo/sample_tickets.csv` via `POST /tickets/import?auto_classify=true` returns `200` with `total: 50`, `successful: 50`, `failed: 0`.
- [ ] Uploading `demo/sample_tickets.json` returns `200` with `successful: 20`.
- [ ] Uploading `demo/sample_tickets.xml` returns `200` with `successful: 30`.
- [ ] Uploading `demo/invalid_tickets.csv`, `demo/invalid_tickets.json`, or `demo/invalid_tickets.xml` returns `200` with valid rows persisted (`successful >= 1`) and exact row/field failure messages in `errors`.
- [ ] Uploading malformed XML (`<tickets><ticket>`) or an unsupported file extension (`.txt`) returns `400`.
- [ ] Uploading an XML payload containing a `<!DOCTYPE>` / `<!ENTITY>` XXE declaration is rejected safely with `400`.

### Auto-Classification, Manual Override & Reset

- [ ] Updating a ticket's `category` or `priority` via `PUT /tickets/{id}` flips `classification_overridden` to `true`.
- [ ] Calling `POST /tickets/{id}/auto-classify?force=false` on an overridden ticket preserves the manual category/priority and keeps `classification_overridden=true`.
- [ ] Calling `POST /tickets/{id}/auto-classify` (default `force=true`) recomputes category/priority, updates confidence/reasoning/keywords, and resets `classification_overridden` to `false`.
- [ ] Calling `POST /tickets/non-existent-id/auto-classify` returns `404`.

### UI Responsiveness & Feedback (Desktop & Mobile)

- [ ] **Desktop (`>= 1280px`):** Ticket queue, filters, detail/override drawer or panel, and bulk import modal render cleanly without horizontal overflow or clipped buttons.
- [ ] **Mobile (`~375px–430px`):** Layout stacks cleanly; filters, ticket cards/rows, and action buttons remain reachable and legible without horizontal page scroll.
- [ ] **Create / Update / Delete / Re-classify Flows:** Performing actions in the UI updates the ticket list immediately and reflects override badges/confidence scores accurately.
- [ ] **Toast Feedback:** Success toasts appear on ticket creation, update, auto-classification, and bulk import; error toasts surface validation or network failures clearly.

---

## 6. Performance Benchmarks

Measured via `pytest tests/test_performance.py -s` against the FastAPI `TestClient` backed by an isolated SQLite WAL database:

| Benchmark | Test Case | Measured | Target | Status |
| --- | --- | ---: | ---: | --- |
| Single ticket create (20-run average) | `test_perf_single_ticket_create` | **6.34 ms** | `< 50 ms` | PASS |
| Bulk import 50 CSV tickets (`auto_classify=true`) | `test_perf_bulk_import_50_csv_tickets` | **430.83 ms** | `< 2,000 ms` | PASS |
| List & filter across 100 tickets | `test_perf_list_and_filter_100_tickets` | **3.29 ms** | `< 100 ms` | PASS |
| Auto-classify throughput (100 tickets) | `test_perf_auto_classify_throughput` | **19.39 ms** | `< 500 ms` | PASS |
| 30 concurrent mixed `GET`/`POST` requests (15 workers) | `test_perf_concurrent_mixed_workload` | **213.97 ms** | `< 3,000 ms` | PASS |

---

## 7. Test Isolation & Troubleshooting

### Per-Test SQLite Isolation (`tests/conftest.py`)

- `test_db_path` generates a fresh `<tmp_path>/test_tickets.db` per test function.
- `app` calls `create_app(db_path=test_db_path)` so each test receives an independent FastAPI instance and repository.
- `client` wraps `TestClient(app)` in a context manager so startup/shutdown lifespan hooks run cleanly and database files are automatically cleaned up by pytest's `tmp_path` retention policy.
- Never point `TICKETS_DB_PATH` at a production or manual-demo database file when running automated tests; `conftest.py` explicitly overrides the DB path per test.

### SQLite WAL Mode & Concurrency (`src/database.py`)

Every connection opened by `Database.get_connection()` configures:

- `PRAGMA journal_mode=WAL;` — allows concurrent readers alongside writers.
- `PRAGMA busy_timeout=5000;` (plus `timeout=5.0` and `check_same_thread=False`) — prevents transient `database is locked` errors under multi-threaded requests (`test_integration.py` and `test_performance.py`).
- `PRAGMA foreign_keys=ON;` — enforces `ON DELETE CASCADE` on `classification_logs`.

If you ever observe `sqlite3.OperationalError: database is locked` during manual stress testing on a slow disk, ensure no external SQLite GUI browser holds an open write transaction on `tickets.db` (`-wal` / `-shm` sidecar files must remain writable alongside `tickets.db`).

### Common Troubleshooting

- **Windows PowerShell blocks `.venv\Scripts\Activate.ps1`:**
  Run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in the current PowerShell session, then re-run `.\.venv\Scripts\Activate.ps1`, **or** invoke pytest directly without activating:
  ```powershell
  .\.venv\Scripts\python.exe -m pytest --cov=src --cov-fail-under=85
  ```
- **`ModuleNotFoundError: No module named 'src'`:**
  Ensure you run `pytest` from inside `homework-2/` where `pytest.ini` (`pythonpath = .`) resides.
- **Coverage gate fails locally after partial run:**
  Running a single file with `--cov=src --cov-fail-under=85` only measures coverage for that file and will trip the 85% threshold. Omit `--cov-fail-under=85` for targeted runs, or run the full suite (`pytest --cov=src --cov-fail-under=85`).
- **Performance test jitter on heavily loaded machines:**
  Close CPU-heavy background tasks or run `pytest tests/test_performance.py -s -v` standalone to avoid contention during timing assertions.
