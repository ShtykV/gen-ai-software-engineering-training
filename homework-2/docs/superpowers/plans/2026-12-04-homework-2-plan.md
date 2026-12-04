# Homework 2: Intelligent Customer Support System — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a self-contained Intelligent Customer Support System in `homework-2/` with a FastAPI + SQLite REST API, CSV/JSON/XML bulk import, rule-based auto-classification, React + Vite + TypeScript UI, >85% pytest coverage, multi-level documentation, and MCP memory plugin artifacts.

**Architecture:** Layered Python FastAPI backend (`models`, `database`, `repositories`, `services`, `routers`) backed by SQLite in WAL mode for concurrent safety, paired with a responsive React + Vite + TypeScript frontend consuming the live REST API. Persistent cross-session AI memory is provided by `@modelcontextprotocol/server-memory` storing a committable JSONL graph in `homework-2/.memory/memory.jsonl`.

**Tech Stack:** Python 3.12, FastAPI, Pydantic v2 (`email-validator`), Uvicorn, SQLite3 (WAL), `python-multipart`, `pytest`, `pytest-cov`, `httpx`; Node.js 24, React 18, Vite, TypeScript; `@modelcontextprotocol/server-memory`.

**Spec:** `homework-2/docs/superpowers/specs/2026-12-04-homework-2-design.md` (and `homework-2/TASKS.md`)

## Global Constraints

- All project files live strictly inside `homework-2/` on branch `homework-2-submission`; never modify `homework-1/` or other homework directories.
- Never commit `.venv/`, `node_modules/`, `__pycache__/`, `.pytest_cache/`, `.coverage`, `*.db`, secrets, or machine-local absolute paths.
- Ticket schema must match `TASKS.md` exact enums, field names, and bounds: `subject` 1–200 chars, `description` 10–2000 chars, valid `customer_email`, 6 categories, 4 priorities, 5 statuses, metadata (`source`, `browser`, `device_type`).
- Validation errors return HTTP `400 Bad Request` (via custom FastAPI `RequestValidationError` handler), missing resources return `404 Not Found`, creation returns `201 Created`, delete returns `204 No Content`.
- Backend test coverage must be `>85%` (`pytest --cov=src --cov-fail-under=85`) across all 8 required test files in `homework-2/tests/`.
- Documentation must include `README.md` (author `Vasyl Shtyk`, AI usage, Memory plugin section), `HOWTORUN.md`, `docs/API_REFERENCE.md`, `docs/ARCHITECTURE.md`, `docs/TESTING_GUIDE.md`, `docs/memory-setup.md`, and ≥3 Mermaid diagrams.

## Review Focus

1. **Whitespace-only subject/description:** A subject of `"   "` or description of `"          "` passes raw `len()` checks if not stripped before validation; must be rejected with `400`. (Pinned in Task 1 `test_ticket_model.py`)
2. **XML XXE / malformed or empty XML payload:** Malformed XML or XML with missing `<tickets>` root or `<ticket>` entries must return `400` with a clear error message, never a `500` or unsafe external entity resolution. (Pinned in Task 3 `test_import_xml.py`)
3. **CSV BOM (`utf-8-sig`) and mixed valid/invalid rows:** Excel-exported CSVs often include a UTF-8 BOM (`\ufeffcustomer_id`) and trailing empty lines; parser must strip BOM, skip blank lines, import valid rows, and report exact row numbers for failed rows. (Pinned in Task 3 `test_import_csv.py`)
4. **SQLite concurrent write contention (`database is locked`):** 20+ simultaneous POST/PUT/GET requests can trigger lock errors without WAL mode + `busy_timeout` + proper connection handling; must succeed with 0 errors. (Pinned in Task 5 `test_integration.py`)
5. **Reopening a resolved ticket & manual classification override:** Updating `status` from `resolved` back to `in_progress` should clear `resolved_at`; manually changing `category` or `priority` via `PUT` must set `classification_overridden = True`, while explicit `POST /tickets/{id}/auto-classify` must recompute and reset `classification_overridden = False`. (Pinned in Task 4 `test_ticket_api.py`)

---

### Task 1: Project Setup, Ticket Models & Validation

**Files:**
- Create: `homework-2/.gitignore`
- Create: `homework-2/requirements.txt`
- Create: `homework-2/pytest.ini`
- Create: `homework-2/src/__init__.py`
- Create: `homework-2/src/config.py`
- Create: `homework-2/src/models/__init__.py`
- Create: `homework-2/src/models/ticket.py`
- Test: `homework-2/tests/test_ticket_model.py`

**Interfaces:**
- Consumes: none
- Produces:
  - `TicketCategory`, `TicketPriority`, `TicketStatus`, `TicketSource`, `DeviceType` (`str, Enum`) in `src.models.ticket`
  - `TicketMetadata(BaseModel)`: `source: TicketSource = TicketSource.WEB_FORM`, `browser: str = "Unknown"`, `device_type: DeviceType = DeviceType.DESKTOP`
  - `TicketCreate(BaseModel)`: `customer_id`, `customer_email`, `customer_name`, `subject`, `description`, `category: TicketCategory | None = None`, `priority: TicketPriority | None = None`, `status: TicketStatus = TicketStatus.NEW`, `assigned_to: str | None = None`, `tags: list[str] = []`, `metadata: TicketMetadata = TicketMetadata()`, `auto_classify: bool = False`
  - `TicketUpdate(BaseModel)`: all fields optional with same validators
  - `Ticket(BaseModel)`: full persisted model including `id`, `created_at`, `updated_at`, `resolved_at`, `classification_confidence`, `classification_reasoning`, `classification_keywords`, `classification_overridden`
  - `ClassificationResult(BaseModel)`: `ticket_id`, `category`, `priority`, `confidence`, `reasoning`, `keywords_found`
  - `ImportErrorDetail(BaseModel)`, `ImportSummary(BaseModel)`: `total`, `successful`, `failed`, `imported_ids`, `errors`
  - `Settings` in `src.config` with `database_path: str` (env `TICKETS_DB_PATH`, default `tickets.db`)

- [ ] **Step 1: Create `.gitignore`, `requirements.txt`, `pytest.ini`, and package `__init__.py` files**

Include in `requirements.txt`: `fastapi>=0.115.0`, `uvicorn[standard]>=0.32.0`, `pydantic[email]>=2.9.0`, `python-multipart>=0.0.12`, `defusedxml>=0.7.1`, `pytest>=8.3.0`, `pytest-cov>=5.0.0`, `httpx>=0.27.0`.
In `pytest.ini`: set `pythonpath = .` and `testpaths = tests`.
In `.gitignore`: ignore `.venv/`, `__pycache__/`, `.pytest_cache/`, `.coverage`, `htmlcov/`, `*.db`, `*.db-wal`, `*.db-shm`, `frontend/node_modules/`, `frontend/dist/`.

- [ ] **Step 2: Create local venv and install Python dependencies**

Run (from `homework-2/`): `python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt`
Expected: All packages install cleanly with exit code 0.

- [ ] **Step 3: Write failing model validation tests in `homework-2/tests/test_ticket_model.py`**

Write ≥10 tests covering:
- `test_valid_ticket_create_defaults` (defaults for status=`new`, tags=`[]`, metadata defaults)
- `test_invalid_email_rejected` (`"not-an-email"` raises `ValidationError`)
- `test_subject_length_bounds` (empty `""`, whitespace-only `"   "`, and 201-char string fail; 1-char and 200-char pass)
- `test_description_length_bounds` (9-char, whitespace-only `"          "`, and 2001-char fail; 10-char and 2000-char pass)
- `test_invalid_category_enum_rejected`
- `test_invalid_priority_enum_rejected`
- `test_invalid_status_enum_rejected`
- `test_metadata_validation` (invalid `source` or `device_type` fails; valid values pass)
- `test_tags_whitespace_normalization` (strips whitespace, drops empty strings)
- `test_ticket_update_partial_fields` (allows updating only `priority` or `status`)

- [ ] **Step 4: Run test to verify it fails**

Run: `.\.venv\Scripts\pytest tests/test_ticket_model.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'src.models.ticket'`).

- [ ] **Step 5: Implement `src/config.py` and `src/models/ticket.py`**

Implement all enums, Pydantic v2 models, `field_validator`s (stripping whitespace before min/max length checks on `subject`, `description`, `customer_id`, `customer_name`, normalizing `tags`), and `Settings`.

- [ ] **Step 6: Run tests to verify they pass**

Run: `.\.venv\Scripts\pytest tests/test_ticket_model.py -v`
Expected: All 10+ tests PASS.

- [ ] **Step 7: Commit Task 1**

```bash
git add homework-2/.gitignore homework-2/requirements.txt homework-2/pytest.ini homework-2/src homework-2/tests/test_ticket_model.py
git commit -m "feat(homework-2): add project setup and validated ticket Pydantic models"
```

---

### Task 2: SQLite Database Layer, Repository & Auto-Classification Engine

**Files:**
- Create: `homework-2/src/database.py`
- Create: `homework-2/src/repositories/__init__.py`
- Create: `homework-2/src/repositories/ticket_repository.py`
- Create: `homework-2/src/services/__init__.py`
- Create: `homework-2/src/services/classifier.py`
- Test: `homework-2/tests/test_categorization.py`

**Interfaces:**
- Consumes: `src.models.ticket.*`
- Produces:
  - `Database(db_path: str)` in `src.database`: `init_schema() -> None`, `get_connection() -> ContextManager[sqlite3.Connection]` (sets `PRAGMA journal_mode=WAL; PRAGMA busy_timeout=5000; PRAGMA foreign_keys=ON;`)
  - `TicketRepository(db: Database)` in `src.repositories.ticket_repository`:
    - `create(ticket: Ticket) -> Ticket`
    - `get_by_id(ticket_id: str) -> Ticket | None`
    - `list_tickets(category=None, priority=None, status=None, assigned_to=None, search=None, limit=100, offset=0) -> tuple[list[Ticket], int]`
    - `update(ticket: Ticket) -> Ticket`
    - `delete(ticket_id: str) -> bool`
    - `log_classification(ticket_id: str, result: ClassificationResult, triggered_by: str) -> None`
    - `get_classification_logs(ticket_id: str) -> list[dict]`
  - `TicketClassifier` in `src.services.classifier`:
    - `classify(subject: str, description: str, ticket_id: str = "") -> ClassificationResult`

- [ ] **Step 1: Write failing classification tests in `homework-2/tests/test_categorization.py`**

Write ≥12 tests covering:
- `test_classify_account_access` ("Cannot login, 2FA password reset broken" -> `account_access`)
- `test_classify_technical_issue` ("App crashes with 500 error and timeout" -> `technical_issue`)
- `test_classify_billing_question` ("Double charge on my invoice, need refund" -> `billing_question`)
- `test_classify_feature_request` ("Feature request: please add dark mode enhancement" -> `feature_request`)
- `test_classify_bug_report` ("Bug report with steps to reproduce and expected vs actual behavior" -> `bug_report`)
- `test_classify_other_fallback` ("Hello team, just checking on general office hours" -> `other`, confidence in `[0.30, 0.50]`)
- `test_priority_urgent_keywords` ("production down", "can't access", "critical", "security" -> `urgent`)
- `test_priority_high_keywords` ("important", "blocking", "asap" -> `high`)
- `test_priority_medium_default` (no priority keywords -> `medium`)
- `test_priority_low_keywords` ("minor", "cosmetic", "suggestion" -> `low`)
- `test_confidence_bounds_and_keywords_and_reasoning` (confidence in `[0.30, 0.99]`, non-empty `reasoning`, matched `keywords_found`)
- `test_subject_weighted_higher_than_description` (subject match breaks tie against description-only match)

- [ ] **Step 2: Run test to verify it fails**

Run: `.\.venv\Scripts\pytest tests/test_categorization.py -v`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement `src/database.py`, `src/repositories/ticket_repository.py`, and `src/services/classifier.py`**

- `database.py`: creates `tickets` and `classification_logs` tables (with `ON DELETE CASCADE` on `ticket_id`) and indexes on `category`, `priority`, `status`, `created_at`. Uses thread-safe connections with `WAL` + `busy_timeout=5000`.
- `classifier.py`: deterministic keyword scoring (`subject` weight 2.0, `description` weight 1.0), priority rules strictly matching `TASKS.md` (`urgent` > `high` > `low` > default `medium`), confidence formula in `[0.30, 0.99]`, human-readable `reasoning`, `keywords_found` deduplicated list, and `logging.getLogger(__name__).info(...)` on every classification.

- [ ] **Step 4: Run tests to verify they pass**

Run: `.\.venv\Scripts\pytest tests/test_categorization.py -v`
Expected: All 12+ tests PASS.

- [ ] **Step 5: Commit Task 2**

```bash
git add homework-2/src/database.py homework-2/src/repositories homework-2/src/services homework-2/tests/test_categorization.py
git commit -m "feat(homework-2): add SQLite repository and rule-based auto-classifier"
```

---

### Task 3: Multi-Format Importers (CSV, JSON, XML) & Sample Data

**Files:**
- Create: `homework-2/src/services/importers.py`
- Create: `homework-2/demo/sample_tickets.csv` (50 valid tickets)
- Create: `homework-2/demo/sample_tickets.json` (20 valid tickets)
- Create: `homework-2/demo/sample_tickets.xml` (30 valid tickets)
- Create: `homework-2/demo/invalid_tickets.csv`
- Create: `homework-2/demo/invalid_tickets.json`
- Create: `homework-2/demo/invalid_tickets.xml`
- Create: `homework-2/tests/fixtures/` (copy or reference clean small fixtures for unit tests)
- Test: `homework-2/tests/test_import_csv.py`
- Test: `homework-2/tests/test_import_json.py`
- Test: `homework-2/tests/test_import_xml.py`

**Interfaces:**
- Consumes: `src.models.ticket.TicketCreate`, `ImportErrorDetail`
- Produces:
  - `ImportParseError(ValueError)` in `src.services.importers`
  - `ParsedRow` dataclass: `row_number: int`, `ticket: TicketCreate | None`, `errors: list[ImportErrorDetail]`
  - `parse_csv(content: bytes) -> list[ParsedRow]`
  - `parse_json(content: bytes) -> list[ParsedRow]`
  - `parse_xml(content: bytes) -> list[ParsedRow]`
  - `detect_format(filename: str | None, content_type: str | None) -> str` (`"csv" | "json" | "xml"`, raises `ImportParseError` if unsupported)
  - `parse_tickets(content: bytes, fmt: str) -> list[ParsedRow]`

- [ ] **Step 1: Generate sample data files in `homework-2/demo/` and `homework-2/tests/fixtures/`**

Create realistic, diverse tickets covering all 6 categories and 4 priorities:
- `demo/sample_tickets.csv`: exactly 50 valid tickets
- `demo/sample_tickets.json`: exactly 20 valid tickets
- `demo/sample_tickets.xml`: exactly 30 valid tickets
- `demo/invalid_tickets.{csv,json,xml}` + compact unit-test fixtures in `tests/fixtures/`

- [ ] **Step 2: Write failing importer tests**

- `tests/test_import_csv.py` (≥6 tests): valid 50-row sample CSV, UTF-8 BOM + blank lines, partial valid/invalid rows with row numbers, missing required headers, empty CSV raises `ImportParseError`, tags/metadata flattening (`tags` semicolon/comma separated, `source`/`browser`/`device_type` columns).
- `tests/test_import_json.py` (≥5 tests): valid 20-ticket sample JSON array, wrapped `{"tickets": [...]}` object, malformed JSON syntax raises `ImportParseError`, partial invalid records reported, empty array raises `ImportParseError`.
- `tests/test_import_xml.py` (≥5 tests): valid 30-ticket sample XML, malformed XML raises `ImportParseError`, missing `<ticket>` children raises `ImportParseError`, partial invalid elements reported, XXE entity payload rejected safely via `defusedxml`.

- [ ] **Step 3: Run tests to verify they fail**

Run: `.\.venv\Scripts\pytest tests/test_import_csv.py tests/test_import_json.py tests/test_import_xml.py -v`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 4: Implement `src/services/importers.py`**

- CSV: decode with `utf-8-sig`, `csv.DictReader`, skip empty rows, verify required headers (`customer_id`, `customer_email`, `customer_name`, `subject`, `description`), map flat metadata columns and `;`/`,`-separated tags.
- JSON: `json.loads`, accept list or `{"tickets": [...]}`, reject non-list/empty with `ImportParseError`.
- XML: `defusedxml.ElementTree.fromstring`, locate `<ticket>` elements under root, parse `<tags><tag>` and `<metadata>`, reject malformed/empty with `ImportParseError`.
- Validate each record with `TicketCreate.model_validate(...)` and collect row-level `ImportErrorDetail` without aborting valid rows.

- [ ] **Step 5: Run tests to verify they pass**

Run: `.\.venv\Scripts\pytest tests/test_import_csv.py tests/test_import_json.py tests/test_import_xml.py -v`
Expected: All 16+ tests PASS.

- [ ] **Step 6: Commit Task 3**

```bash
git add homework-2/src/services/importers.py homework-2/demo homework-2/tests/fixtures homework-2/tests/test_import_*.py
git commit -m "feat(homework-2): add CSV/JSON/XML importers and sample ticket datasets"
```

---

### Task 4: FastAPI Service, REST Endpoints & Error Handling

**Files:**
- Create: `homework-2/src/services/ticket_service.py`
- Create: `homework-2/src/routers/__init__.py`
- Create: `homework-2/src/routers/tickets.py`
- Create: `homework-2/src/main.py`
- Create: `homework-2/tests/conftest.py`
- Test: `homework-2/tests/test_ticket_api.py`

**Interfaces:**
- Consumes: `src.models.ticket.*`, `src.database.Database`, `src.repositories.ticket_repository.TicketRepository`, `src.services.classifier.TicketClassifier`, `src.services.importers.*`
- Produces:
  - `TicketService(repo: TicketRepository, classifier: TicketClassifier)` in `src.services.ticket_service`:
    - `create_ticket(data: TicketCreate, auto_classify: bool = False) -> Ticket`
    - `get_ticket(ticket_id: str) -> Ticket | None`
    - `list_tickets(category, priority, status, assigned_to, search, limit, offset) -> dict`
    - `update_ticket(ticket_id: str, data: TicketUpdate) -> Ticket | None`
    - `delete_ticket(ticket_id: str) -> bool`
    - `auto_classify_ticket(ticket_id: str, triggered_by: str = "manual_endpoint") -> ClassificationResult | None`
    - `import_tickets(content: bytes, filename: str | None, content_type: str | None, auto_classify: bool = False) -> ImportSummary`
  - `create_app(db_path: str | None = None) -> FastAPI` in `src.main` (with CORS middleware, custom `RequestValidationError` -> `400` handler, `/health` endpoint, tickets router)

- [ ] **Step 1: Write `tests/conftest.py` and failing API tests in `homework-2/tests/test_ticket_api.py`**

In `conftest.py`: create temp-file SQLite DB per test via `tmp_path` so WAL + multi-threaded tests work cleanly and isolate every test.
In `test_ticket_api.py`, write ≥13 tests covering:
- `test_health_check` (`GET /health` -> 200)
- `test_create_ticket_success` (`POST /tickets` -> 201 with UUID, timestamps, defaults)
- `test_create_ticket_with_auto_classify` (`POST /tickets?auto_classify=true` -> 201 with populated category, priority, confidence, reasoning)
- `test_create_ticket_validation_error_returns_400` (invalid email / short description -> 400)
- `test_get_ticket_by_id_success` (`GET /tickets/{id}` -> 200)
- `test_get_ticket_not_found_returns_404`
- `test_list_tickets_and_filters` (filter by category, priority, status, search)
- `test_update_ticket_success_and_manual_override` (`PUT /tickets/{id}` sets `classification_overridden=True`, sets `resolved_at` when status=`resolved`, clears `resolved_at` when reopened to `in_progress`)
- `test_update_ticket_not_found_returns_404`
- `test_delete_ticket_success_and_not_found` (`DELETE /tickets/{id}` -> 204, second delete -> 404)
- `test_auto_classify_endpoint_success_and_resets_override` (`POST /tickets/{id}/auto-classify` -> 200 with category, priority, confidence, reasoning, keywords_found; resets `classification_overridden=False`)
- `test_auto_classify_not_found_returns_404`
- `test_bulk_import_endpoint_csv_json_xml_and_malformed_400` (`POST /tickets/import` multipart upload returns summary; malformed file returns 400)

- [ ] **Step 2: Run test to verify it fails**

Run: `.\.venv\Scripts\pytest tests/test_ticket_api.py -v`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement `src/services/ticket_service.py`, `src/routers/tickets.py`, and `src/main.py`**

Wire all endpoints matching the spec, register `CORSMiddleware` (allowing `http://localhost:5173`, `http://127.0.0.1:5173`, `*` for local dev), and register `RequestValidationError` -> `400` handler.

- [ ] **Step 4: Run tests to verify they pass**

Run: `.\.venv\Scripts\pytest tests/test_ticket_api.py -v`
Expected: All 13+ tests PASS.

- [ ] **Step 5: Commit Task 4**

```bash
git add homework-2/src/services/ticket_service.py homework-2/src/routers homework-2/src/main.py homework-2/tests/conftest.py homework-2/tests/test_ticket_api.py
git commit -m "feat(homework-2): implement FastAPI REST endpoints and ticket service"
```

---

### Task 5: Integration, Concurrency & Performance Tests + Coverage Gate

**Files:**
- Test: `homework-2/tests/test_integration.py`
- Test: `homework-2/tests/test_performance.py`

**Interfaces:**
- Consumes: `create_app` from `src.main`, `demo/sample_tickets.{csv,json,xml}`
- Produces: verified >85% test coverage and recorded benchmark numbers for `TESTING_GUIDE.md`

- [ ] **Step 1: Write integration tests in `homework-2/tests/test_integration.py`**

Write ≥5 tests covering:
- `test_complete_ticket_lifecycle` (create -> get -> auto-classify -> manual override -> resolve -> reopen -> delete -> 404)
- `test_bulk_import_with_auto_classification` (import `demo/sample_tickets.csv` with `auto_classify=true`, verify 50 imported and all have confidence & reasoning)
- `test_concurrent_operations_25_simultaneous_requests` (`ThreadPoolExecutor(max_workers=25)` creating/listing/classifying simultaneously against WAL SQLite with zero 500s or lock errors)
- `test_combined_filtering_category_priority_status` (import JSON + XML, filter by combined `category` + `priority` + `status` + `search`)
- `test_delete_ticket_cascades_classification_logs` (verify classification logs created on classify and deleted when ticket is deleted)

- [ ] **Step 2: Write performance benchmark tests in `homework-2/tests/test_performance.py`**

Write ≥5 tests covering:
- `test_perf_single_ticket_create` (average < 50ms)
- `test_perf_bulk_import_50_csv_tickets` (< 2.0s)
- `test_perf_list_and_filter_100_tickets` (import CSV+JSON+XML = 100 tickets, filtered list < 100ms)
- `test_perf_auto_classify_throughput` (100 classifications < 500ms)
- `test_perf_concurrent_mixed_workload` (30 concurrent mixed GET/POST requests < 3.0s)

- [ ] **Step 3: Run full test suite with coverage gate (>85%)**

Run: `.\.venv\Scripts\pytest --cov=src --cov-report=term-missing --cov-fail-under=85 -v`
Expected: All tests across all 8 test files PASS and total coverage is >85% (target ~90%+). Record exact test counts and benchmark timings for `TESTING_GUIDE.md`.

- [ ] **Step 4: Commit Task 5**

```bash
git add homework-2/tests/test_integration.py homework-2/tests/test_performance.py
git commit -m "test(homework-2): add integration, concurrency, and performance test suites"
```

---

### Task 6: React + Vite + TypeScript Front-End & Live Verification

**Files:**
- Create: `homework-2/frontend/package.json`
- Create: `homework-2/frontend/tsconfig.json`
- Create: `homework-2/frontend/vite.config.ts`
- Create: `homework-2/frontend/index.html`
- Create: `homework-2/frontend/src/main.tsx`
- Create: `homework-2/frontend/src/types/ticket.ts`
- Create: `homework-2/frontend/src/api/ticketsApi.ts`
- Create: `homework-2/frontend/src/components/FilterBar.tsx`
- Create: `homework-2/frontend/src/components/TicketList.tsx`
- Create: `homework-2/frontend/src/components/TicketFormModal.tsx`
- Create: `homework-2/frontend/src/components/TicketDetailModal.tsx`
- Create: `homework-2/frontend/src/components/ImportModal.tsx`
- Create: `homework-2/frontend/src/components/Toast.tsx`
- Create: `homework-2/frontend/src/App.tsx`
- Create: `homework-2/frontend/src/styles/app.css`

**Interfaces:**
- Consumes: FastAPI REST endpoints at `VITE_API_BASE_URL` (default `http://localhost:8000`, with Vite dev proxy fallback)
- Produces: Responsive support agent UI with live CRUD, filtering, client-side form validation, bulk CSV/JSON/XML import with error summary, auto-classification trigger + confidence/reasoning display, and toast notifications.

- [ ] **Step 1: Scaffold Vite + React + TypeScript project and install npm dependencies**

Create `package.json`, `tsconfig.json`, `vite.config.ts`, `index.html`, and run `npm install` in `homework-2/frontend/`.

- [ ] **Step 2: Implement `types/ticket.ts` and `api/ticketsApi.ts`**

Typed API client covering `listTickets`, `getTicket`, `createTicket`, `updateTicket`, `deleteTicket`, `autoClassifyTicket`, `importTickets` with structured error parsing.

- [ ] **Step 3: Implement UI components, `App.tsx`, and responsive `styles/app.css`**

Ensure:
- Desktop table + mobile card layout (`@media (max-width: 768px)`).
- Client-side validation in `TicketFormModal` matching backend bounds (email regex, subject 1–200, description 10–2000).
- `TicketDetailModal` displays metadata (`source`, `browser`, `device_type`), tags, classification card (category, priority, confidence bar, reasoning, keywords, overridden badge), and `Auto-Classify` button.
- `ImportModal` supports `.csv`, `.json`, `.xml` file upload, `auto_classify` toggle, and displays `total`/`successful`/`failed` + row-level error list.
- Zero hardcoded ticket arrays.

- [ ] **Step 4: Build frontend to verify TypeScript & Vite bundle**

Run (from `homework-2/frontend/`): `npm run build`
Expected: `tsc` and `vite build` succeed with 0 errors.

- [ ] **Step 5: Run live end-to-end verification and capture `docs/screenshots/ui.png` & `docs/screenshots/test_coverage.png`**

Start FastAPI + Vite dev server, import `demo/sample_tickets.json` with `auto_classify=true`, verify UI renders real tickets, filters, detail view, and capture `homework-2/docs/screenshots/ui.png` and `homework-2/docs/screenshots/test_coverage.png`.

- [ ] **Step 6: Commit Task 6**

```bash
git add homework-2/frontend homework-2/docs/screenshots/ui.png homework-2/docs/screenshots/test_coverage.png
git commit -m "feat(homework-2): add responsive React TypeScript UI and verification screenshots"
```

---

### Task 7: Multi-Level Documentation (Multi-Model Generation)

**Files:**
- Create: `homework-2/docs/API_REFERENCE.md` (API Consumers — generated with `flash` model)
- Create: `homework-2/docs/ARCHITECTURE.md` (Technical Leads — generated with `pro` model, ≥2 Mermaid diagrams)
- Create: `homework-2/docs/TESTING_GUIDE.md` (QA Engineers — generated with `flash` model, Mermaid test pyramid + real benchmarks table)
- Create: `homework-2/HOWTORUN.md` (Reproducible setup/run/test guide)
- Modify: `homework-2/README.md` (Developers — Mermaid architecture diagram, author `Vasyl Shtyk`, AI usage documentation noting models used per doc, Memory plugin section)

- [ ] **Step 1: Dispatch subagents with different models (`flash`, `pro`, `inherit`) to generate `API_REFERENCE.md`, `ARCHITECTURE.md`, and `TESTING_GUIDE.md`**

Provide each subagent with exact verified schemas, endpoints, test counts, coverage percentage, and benchmark timings from Tasks 1–6.

- [ ] **Step 2: Write `homework-2/HOWTORUN.md` and `homework-2/README.md`**

Ensure `README.md` includes:
- Author: `Vasyl Shtyk`
- Mermaid architecture diagram (bringing total across docs to ≥4 Mermaid diagrams)
- Context-Model-Prompt framework notes & multi-model AI usage table
- Memory Plugin section referencing `docs/memory-setup.md` and `.memory/memory.jsonl`
- Links to all docs and screenshots.

- [ ] **Step 3: Commit Task 7**

```bash
git add homework-2/README.md homework-2/HOWTORUN.md homework-2/docs/API_REFERENCE.md homework-2/docs/ARCHITECTURE.md homework-2/docs/TESTING_GUIDE.md
git commit -m "docs(homework-2): add multi-level documentation with Mermaid diagrams"
```

---

### Task 8: Memory Plugin Setup, Cross-Session Recall & Final Verification (Task 7 of TASKS.md)

**Files:**
- Create: `homework-2/docs/memory-setup.md`
- Create: `homework-2/.memory/memory.jsonl` (populated via `@modelcontextprotocol/server-memory` MCP tools, sanitized of any absolute paths or secrets)
- Add (user-captured at checkpoints):
  - `homework-2/docs/screenshots/memory_plugin_active.png`
  - `homework-2/docs/screenshots/memory_entries.png`
  - `homework-2/docs/screenshots/memory_recall.png`

- [ ] **Step 1: Checkpoint 1 — Configure `@modelcontextprotocol/server-memory` in Antigravity**

Write `homework-2/docs/memory-setup.md` with install steps, sanitized MCP config snippet, and reproduction guide. Guide user to register `@modelcontextprotocol/server-memory` in Antigravity MCP config pointing to `homework-2/.memory/memory.jsonl` and capture `memory_plugin_active.png`.

- [ ] **Step 2: Store ≥5 durable Homework 2 memory entries**

Populate entities (`Homework2_TechStack`, `Homework2_TicketModel`, `Homework2_ClassificationRules`, `Homework2_ImportFormats`, `Homework2_RunAndTest`, `Homework2_PitfallsAndFixes`) with observations and relations in `homework-2/.memory/memory.jsonl` and capture `memory_entries.png`.

- [ ] **Step 3: Checkpoint 2 — Fresh-session recall verification**

User opens a new Antigravity session, asks the agent to recall Homework 2 stack/rules/run commands from MCP memory without re-pasting context, and saves `homework-2/docs/screenshots/memory_recall.png`.

- [ ] **Step 4: Final verification & commit**

Run: `.\.venv\Scripts\pytest --cov=src --cov-fail-under=85`, `npm --prefix frontend run build`, `git status`, verify no secrets/absolute paths in `.memory/memory.jsonl` or `docs/memory-setup.md`, and commit memory artifacts & screenshots.

```bash
git add homework-2/.memory/memory.jsonl homework-2/docs/memory-setup.md homework-2/docs/screenshots/memory_*.png
git commit -m "feat(homework-2): add MCP memory plugin setup, knowledge graph, and recall evidence"
```
