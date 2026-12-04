# System Architecture — Intelligent Customer Support System

**Audience:** Technical Leads & Architects  
**Component Scope:** `homework-2/` (FastAPI REST Backend, Deterministic Rule-Based Classifier, Multi-Format Importers, SQLite WAL Persistence, React + Vite + TypeScript SPA, and MCP Memory Integration)

---

## 1. Architectural Overview & System Goals

The **Intelligent Customer Support System** is a self-contained, full-stack support ticket triage platform built with a layered **FastAPI** backend (`Python 3.12`), **SQLite (WAL mode)** persistence, and a responsive **React 18 + Vite 6 + TypeScript 5.6** Single-Page Application (SPA).

### Primary System Goals
1. **Multi-Format Ingestion with Fault Isolation:** Accept bulk ticket imports from `CSV`, `JSON`, and `XML` payloads via a unified endpoint (`POST /tickets/import`), isolating invalid records and returning row-accurate diagnostics without aborting valid rows.
2. **Deterministic, Auditable Auto-Classification:** Classify ticket `category` and `priority` offline with zero external LLM latency or API-key dependencies, producing bounded confidence scores (`[0.30, 0.99]`), human-readable reasoning, matched keywords, and an immutable audit trail (`classification_logs`).
3. **Human-in-the-Loop Override Semantics:** Allow support agents to manually adjust `category` or `priority` while tracking `classification_overridden` accurately and respecting override locks when `force=false`.
4. **Thread-Safe Local Concurrency:** Support concurrent browser UI requests, bulk imports, and automated load tests against an embedded SQLite database configured with Write-Ahead Logging (`WAL`), `busy_timeout=5000`, and `ON DELETE CASCADE` foreign keys.
5. **Cross-Session Engineering Continuity:** Persist architecture decisions, data contracts, benchmarks, and resolved pitfalls in a repository-local **MCP Memory** knowledge graph (`homework-2/.memory/memory.jsonl`) so separate AI coding sessions stay consistent without re-prompting full specs.

---

## 2. High-Level Architecture Diagram

The system separates presentation, HTTP transport, business orchestration, pure classification/parsing logic, and relational persistence into distinct boundaries:

```mermaid
flowchart TB
    subgraph Client["Client Tier (Browser)"]
        SPA["React 18 + Vite 6 + TypeScript SPA (App.tsx, FilterBar, TicketList, Modals, Toast)"]
        ApiClient["Typed Fetch Client (frontend/src/api/ticketsApi.ts)"]
        SPA --> ApiClient
    end

    subgraph Backend["Application Tier (FastAPI + Python 3.12)"]
        AppFactory["App Factory & Middleware (src/main.py: CORSMiddleware, Validation->400 Handler, /health)"]
        Router["Tickets APIRouter (src/routers/tickets.py: /tickets/* endpoints)"]
        Service["TicketService Orchestrator (src/services/ticket_service.py)"]
        Classifier["TicketClassifier Engine (src/services/classifier.py: Regex + 2x Subject Weight)"]
        Importers["Multi-Format Importers (src/services/importers.py: CSV, JSON, defusedxml XML)"]
        Models["Pydantic v2 Domain Models (src/models/ticket.py)"]
        Repo["TicketRepository (src/repositories/ticket_repository.py: Parameterized SQL)"]

        AppFactory --> Router
        Router --> Models
        Router --> Service
        Service --> Classifier
        Service --> Importers
        Service --> Repo
        Importers --> Models
        Classifier --> Models
    end

    subgraph Storage["Persistence Tier (SQLite WAL)"]
        DBMgr["Database Manager (src/database.py: WAL, busy_timeout=5000, foreign_keys=ON)"]
        SQLiteFiles["SQLite Database (tickets & classification_logs tables, B-tree indexes)"]
        DBMgr --> SQLiteFiles
        Repo --> DBMgr
    end

    subgraph DevContext["Cross-Session AI Context (Development Workflow)"]
        MCPMem["MCP Memory Server (@modelcontextprotocol/server-memory)"]
        MemFile["Knowledge Graph Store (homework-2/.memory/memory.jsonl)"]
        MCPMem --> MemFile
    end

    ApiClient -->|"HTTP / JSON & Multipart over localhost:8000 (Vite proxy in dev)"| AppFactory
```

---

## 3. Component Descriptions

### 3.1 Backend Layers (`homework-2/src/`)

| Layer / Module | Key Symbols | Responsibilities & Implementation Details |
|---|---|---|
| **Configuration** (`src/config.py`) | `Settings`, `get_settings()` | Frozen dataclass reading environment variables `TICKETS_DB_PATH` (default `"tickets.db"`) and `LOG_LEVEL` (default `"INFO"`). |
| **Domain Models** (`src/models/ticket.py`, `src/models/__init__.py`) | `TicketCategory`, `TicketPriority`, `TicketStatus`, `TicketSource`, `DeviceType`, `TicketMetadata`, `TicketCreate`, `TicketUpdate`, `Ticket`, `ClassificationResult`, `ImportErrorDetail`, `ImportSummary` | Pydantic v2 validation contracts. Enforces `EmailStr`, stripped non-empty `customer_id`/`customer_name`, trimmed `subject` (`1–200` chars) and `description` (`10–2000` chars), blank `assigned_to` normalization to `None`, tag trimming/order-preserving deduplication (`_normalize_tags`), and `TicketMetadata.browser` fallback to `"Unknown"`. |
| **Database Manager** (`src/database.py`) | `Database`, `SCHEMA_SQL`, `get_connection()`, `init_schema()` | Thread-safe SQLite connection manager. Creates parent directories for file-backed DBs, opens connections with `timeout=5.0` and `check_same_thread=False`, sets `sqlite3.Row`, executes `PRAGMA journal_mode=WAL`, `PRAGMA busy_timeout=5000`, and `PRAGMA foreign_keys=ON`, and wraps each context block in commit/rollback/close semantics. |
| **Repository** (`src/repositories/ticket_repository.py`, `src/repositories/__init__.py`) | `TicketRepository`, `_row_to_ticket()`, `_enum_value()` | Pure data-access layer with parameterized SQL queries. Implements `create`, `get_by_id`, `list_tickets` (combining exact enum/assignee filters with multi-column `LIKE ? COLLATE NOCASE` search across `subject`, `description`, `customer_name`, `customer_email`, and `customer_id`, ordered `created_at DESC, id ASC` with `LIMIT`/`OFFSET` and `COUNT(*)`), `update`, `delete` (returning `rowcount > 0`), `log_classification`, and `get_classification_logs` (ordered `id ASC`). |
| **Classifier Service** (`src/services/classifier.py`) | `TicketClassifier`, `CATEGORY_KEYWORDS`, `PRIORITY_KEYWORDS`, `_contains_keyword()` | Stateless, deterministic rule-based classifier. Uses word-boundary regex `(?<!\w)<kw>(?!\w)` on lowercased text, weights subject matches at `2.0` (`SUBJECT_WEIGHT`) vs. description matches at `1.0` (`DESCRIPTION_WEIGHT`), resolves category ties by `(-score, -len(matches))`, falls back to `other` (`0.35` confidence) when unmatched, clamps confidence to `[0.30, 0.99]`, evaluates priority in `urgent -> high -> low -> medium` precedence, and emits structured `INFO` logs. |
| **Importer Service** (`src/services/importers.py`) | `ImportParseError`, `ParsedRow`, `detect_format()`, `parse_tickets()`, `parse_csv()`, `parse_json()`, `parse_xml()`, `_validate_record()` | Multi-format ingestion pipeline. `detect_format()` inspects file extension (`.csv`, `.json`, `.xml`) and falls back to MIME type. `parse_csv()` decodes `utf-8-sig` (Excel BOM safe), verifies required headers, skips blank rows while tracking `reader.line_num`, splits tags on `[;,]+`, and maps flat metadata columns. `parse_json()` accepts either a root JSON array or `{"tickets": [...]}`. `parse_xml()` uses `defusedxml.ElementTree.fromstring` to block XXE/entity attacks and supports single `<ticket>` or wrapper roots with `<tags><tag>` or delimited text. Every candidate record is validated independently via `TicketCreate.model_validate()`. |
| **Application Service** (`src/services/ticket_service.py`) | `TicketService` | Business orchestrator bridging `TicketRepository`, `TicketClassifier`, and `importers`. Generates UUIDv4 IDs and UTC timestamps on `create_ticket()`, respects `auto_classify or data.auto_classify`, manages `resolved_at` (set on `resolved`/`closed`, cleared when reopened), marks `classification_overridden=True` in `update_ticket()` only when `category` or `priority` actually changes, enforces `force` behavior in `auto_classify_ticket()` (skipping overridden tickets when `force=false` and clearing the override flag when run), and aggregates `ImportSummary` in `import_tickets()`. |
| **API Router** (`src/routers/tickets.py`, `src/routers/__init__.py`) | `router`, `get_ticket_service()` | Exposes `/tickets` REST endpoints: `POST ""` (`201`), `POST "/import"` (`200`, supports multipart `UploadFile` or raw request body with `?format=` and `?auto_classify=`, maps `ImportParseError` to HTTP `400`), `GET ""` (`200`, `limit` `1..500`, `offset >= 0`), `GET "/{ticket_id}"` (`200`/`404`), `PUT "/{ticket_id}"` (`200`/`404`), `DELETE "/{ticket_id}"` (`204`/`404`), and `POST "/{ticket_id}/auto-classify"` (`200`/`404`, `?force=true|false`). |
| **Application Entrypoint** (`src/main.py`) | `create_app(db_path)`, `app`, `validation_exception_handler()`, `health_check()` | FastAPI factory enabling test-time DB path injection. Configures logging, adds `CORSMiddleware` (`allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "*"]`, `allow_credentials=False`), wires `db`, `repo`, `classifier`, and `ticket_service` into `app.state`, overrides `RequestValidationError` to return HTTP `400`, exposes `GET /health`, and mounts `tickets_router`. |

### 3.2 Frontend Modules (`homework-2/frontend/src/`)

| Module | Key Exports / Responsibilities |
|---|---|
| **`main.tsx` & Vite Config** (`frontend/src/main.tsx`, `frontend/vite.config.ts`, `frontend/src/vite-env.d.ts`) | Bootstraps React 18 `<StrictMode><App /></StrictMode>` and global stylesheet. `vite.config.ts` serves the dev server on port `5173` and proxies `/tickets` and `/health` to `http://127.0.0.1:8000`. |
| **Type Contracts** (`frontend/src/types/ticket.ts`) | Defines TypeScript unions and interfaces (`Ticket`, `TicketCreatePayload`, `TicketUpdatePayload`, `TicketListResponse`, `ClassificationResult`, `ImportSummary`, `ImportErrorDetail`, `TicketFilters`), dropdown option arrays (`CATEGORY_OPTIONS`, `PRIORITY_OPTIONS`, `STATUS_OPTIONS`, `SOURCE_OPTIONS`, `DEVICE_OPTIONS`), and `formatLabel()`. |
| **API Client** (`frontend/src/api/ticketsApi.ts`) | Typed `fetch` layer targeting `import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'`. Defines `ApiError` (carrying HTTP `status` and Pydantic `details`), formats field validation errors in `handleResponse()`, and exports `checkHealth`, `listTickets`, `getTicket`, `createTicket`, `updateTicket`, `deleteTicket`, `autoClassifyTicket`, and `importTickets`. |
| **State Container** (`frontend/src/App.tsx`) | Coordinates queue fetching (`limit=200`, `150ms` filter debounce), `/health` connection badge, derived KPIs (`totalCount`, `urgent`, `open`, `classified`), modal lifecycles (`create`/`edit`, `detail`, `import`), per-ticket `classifyingId` loading lock, and auto-expiring `4500ms` toast notifications. |
| **Filter Controls** (`frontend/src/components/FilterBar.tsx`) | Search input plus `Category`, `Priority`, and `Status` selectors, visible/total ticket counters, conditional `Clear Filters`, and manual `Refresh` action. |
| **Queue Views** (`frontend/src/components/TicketList.tsx`) | Responsive dual view: desktop `<table>` (`.desktop-only`) and mobile cards (`.mobile-only`), rendering category/priority/status badges, confidence percentage, `Manual` override tag, and `View`, `Edit`, `Classify`, and `Delete` actions. |
| **Create / Edit Form** (`frontend/src/components/TicketFormModal.tsx`) | Unified modal with client-side validation (`EMAIL_REGEX`, non-empty ID/name, trimmed length `1–200` subject and `10–2000` description), Create-mode `auto_classify` toggle disabling manual category/priority inputs, comma-separated tag parsing, and client metadata fields. |
| **Detail Inspector** (`frontend/src/components/TicketDetailModal.tsx`) | Displays full ticket description, confidence progress bar, classification reasoning, matched keyword chips, `Manual Override` badge, `Run Auto-Classify` action, customer/assignment/metadata/timestamp grids, and tags. |
| **Bulk Import Modal** (`frontend/src/components/ImportModal.tsx`) | Accepts `.csv`, `.json`, and `.xml` files, validates extensions client-side, toggles `autoClassify` (default `true`), and renders `ImportSummary` KPI cards plus row-level `ImportErrorDetail` items. |
| **Toast Stack** (`frontend/src/components/Toast.tsx`) & **Styles** (`frontend/src/styles/app.css`) | Accessible `aria-live="polite"` toast notifications (`success`, `error`, `info`) and CSS custom properties with responsive breakpoints at `960px` (2-column KPI/filter grids) and `768px` (switches table to mobile card layout). |

---

## 4. Data Flow Diagrams

### 4.1 Bulk Import Flow (`POST /tickets/import?auto_classify=true`)

This sequence illustrates multipart or raw-body ingestion, format resolution, security-hardened parsing, per-row validation, optional auto-classification, and partial-failure reporting.

```mermaid
sequenceDiagram
    autonumber
    actor Client as Agent UI / API Client
    participant Router as TicketsRouter (routers/tickets.py)
    participant Service as TicketService (services/ticket_service.py)
    participant Importers as Importers (services/importers.py)
    participant Classifier as TicketClassifier (services/classifier.py)
    participant Repo as TicketRepository (repositories/ticket_repository.py)
    participant DB as SQLite WAL (database.py)

    Client->>Router: POST /tickets/import?auto_classify=true (file or raw body)
    Router->>Router: Read bytes, filename, content_type
    Router->>Service: import_tickets(content, filename, content_type, auto_classify=True, fmt)
    Service->>Importers: detect_format(filename, content_type)
    Service->>Importers: parse_tickets(content, resolved_fmt)

    alt Structural or Security Failure (empty, bad UTF-8/JSON, missing CSV headers, XXE/malformed XML)
        Importers-->>Service: raise ImportParseError
        Service-->>Router: propagate ImportParseError
        Router-->>Client: HTTP 400 Bad Request {detail}
    else File Structure Valid
        Importers->>Importers: Parse rows (CSV reader.line_num / JSON list / defusedxml)
        Importers->>Importers: Validate each row via TicketCreate.model_validate()
        Importers-->>Service: list[ParsedRow]

        loop For each ParsedRow in parsed_rows
            alt row.ticket is valid
                Service->>Service: create_ticket(row.ticket, auto_classify=True, triggered_by="bulk_import")
                Service->>Classifier: classify(subject, description, ticket_id)
                Classifier-->>Service: ClassificationResult (category, priority, confidence, reasoning, keywords)
                Service->>Repo: create(ticket)
                Repo->>DB: INSERT INTO tickets (...)
                DB-->>Repo: commit
                Service->>Repo: log_classification(ticket_id, result, "bulk_import")
                Repo->>DB: INSERT INTO classification_logs (...)
                DB-->>Repo: commit
                Service->>Service: Append ticket.id to imported_ids
            else row.ticket is None (row validation failed)
                Service->>Service: failed += 1, extend errors with ImportErrorDetail(row, field, message)
            end
        end

        Service-->>Router: ImportSummary(total, successful, failed, imported_ids, errors)
        Router-->>Client: HTTP 200 OK ImportSummary
    end
```

### 4.2 Ticket Lifecycle & Override Flow

This sequence traces a ticket from un-classified creation through auto-classification, manual agent override via `PUT`, resolution, reopening, and forced re-classification.

```mermaid
sequenceDiagram
    autonumber
    actor Client as Agent UI / API Client
    participant Router as TicketsRouter (routers/tickets.py)
    participant Service as TicketService (services/ticket_service.py)
    participant Classifier as TicketClassifier (services/classifier.py)
    participant Repo as TicketRepository (repositories/ticket_repository.py)
    participant DB as SQLite WAL (database.py)

    Note over Client,DB: 1. Create Ticket (auto_classify=false)
    Client->>Router: POST /tickets {subject, description, ...}
    Router->>Service: create_ticket(payload, auto_classify=False)
    Service->>Repo: create(Ticket: category=other, priority=medium, status=new, resolved_at=None)
    Repo->>DB: INSERT INTO tickets
    Router-->>Client: HTTP 201 Created (Ticket)

    Note over Client,DB: 2. Initial Auto-Classification
    Client->>Router: POST /tickets/{id}/auto-classify
    Router->>Service: auto_classify_ticket(id, triggered_by="manual_endpoint", force=True)
    Service->>Repo: get_by_id(id)
    Service->>Classifier: classify(subject, description, id)
    Classifier-->>Service: ClassificationResult
    Service->>Repo: update(ticket with classification fields, classification_overridden=False)
    Repo->>DB: UPDATE tickets
    Service->>Repo: log_classification(id, result, "manual_endpoint")
    Repo->>DB: INSERT INTO classification_logs
    Router-->>Client: HTTP 200 OK (ClassificationResult)

    Note over Client,DB: 3. Manual Override via PUT
    Client->>Router: PUT /tickets/{id} {category: "technical_issue", priority: "high"}
    Router->>Service: update_ticket(id, TicketUpdate)
    Service->>Repo: get_by_id(id)
    Service->>Service: Detect category/priority delta -> classification_overridden=True
    Service->>Repo: update(updated_ticket)
    Repo->>DB: UPDATE tickets
    Router-->>Client: HTTP 200 OK (classification_overridden=True)

    Note over Client,DB: 4. Resolve & Reopen Status Transitions
    Client->>Router: PUT /tickets/{id} {status: "resolved"}
    Router->>Service: update_ticket(id, status="resolved")
    Service->>Service: status in {resolved, closed} -> set resolved_at=now (keep classification_overridden=True)
    Service->>Repo: update(updated_ticket)
    Repo->>DB: UPDATE tickets
    Router-->>Client: HTTP 200 OK (resolved_at populated)

    Client->>Router: PUT /tickets/{id} {status: "in_progress"}
    Router->>Service: update_ticket(id, status="in_progress")
    Service->>Service: status not resolved/closed -> clear resolved_at=None
    Service->>Repo: update(updated_ticket)
    Repo->>DB: UPDATE tickets
    Router-->>Client: HTTP 200 OK (resolved_at=null)

    Note over Client,DB: 5. Force Re-Classify (Resets Override Flag)
    Client->>Router: POST /tickets/{id}/auto-classify?force=true
    Router->>Service: auto_classify_ticket(id, triggered_by="manual_endpoint", force=True)
    Service->>Classifier: classify(subject, description, id)
    Service->>Repo: update(ticket with new result, classification_overridden=False)
    Repo->>DB: UPDATE tickets
    Service->>Repo: log_classification(id, result, "manual_endpoint")
    Repo->>DB: INSERT INTO classification_logs
    Router-->>Client: HTTP 200 OK (ClassificationResult)
```

*(Note: Calling `POST /tickets/{id}/auto-classify?force=false` while `classification_overridden=True` short-circuits before running `TicketClassifier.classify()`, preserving the agent's manual category and priority.)*

---

## 5. Persistence & Database Schema

Relational persistence is managed in `src/database.py` using SQLite3 configured for concurrent local workloads.

```mermaid
erDiagram
    tickets {
        TEXT id PK
        TEXT customer_id
        TEXT customer_email
        TEXT customer_name
        TEXT subject
        TEXT description
        TEXT category
        TEXT priority
        TEXT status
        TEXT created_at
        TEXT updated_at
        TEXT resolved_at
        TEXT assigned_to
        TEXT tags_json
        TEXT metadata_json
        REAL classification_confidence
        TEXT classification_reasoning
        TEXT classification_keywords_json
        INTEGER classification_overridden
    }

    classification_logs {
        INTEGER id PK
        TEXT ticket_id FK
        TEXT category
        TEXT priority
        REAL confidence
        TEXT reasoning
        TEXT keywords_json
        TEXT triggered_by
        TEXT created_at
    }

    tickets ||--o{ classification_logs : "ON DELETE CASCADE"
```

### 5.1 Tables & Constraints

1. **`tickets`**
   - Primary key: `id TEXT PRIMARY KEY` (UUIDv4 string).
   - Core fields: `customer_id`, `customer_email`, `customer_name`, `subject`, `description`, `category`, `priority`, `status` (all `TEXT NOT NULL`).
   - Lifecycle & routing: `created_at TEXT NOT NULL`, `updated_at TEXT NOT NULL`, `resolved_at TEXT` (nullable), `assigned_to TEXT` (nullable).
   - Structured JSON blobs: `tags_json TEXT NOT NULL`, `metadata_json TEXT NOT NULL`, `classification_keywords_json TEXT NOT NULL`.
   - Classification state: `classification_confidence REAL` (nullable), `classification_reasoning TEXT` (nullable), `classification_overridden INTEGER NOT NULL DEFAULT 0`.

2. **`classification_logs`**
   - Primary key: `id INTEGER PRIMARY KEY AUTOINCREMENT`.
   - Foreign key: `ticket_id TEXT NOT NULL` with `FOREIGN KEY (ticket_id) REFERENCES tickets(id) ON DELETE CASCADE`.
   - Audit columns: `category`, `priority`, `confidence` (`REAL NOT NULL`), `reasoning`, `keywords_json`, `triggered_by` (`"auto_on_create"`, `"bulk_import"`, or `"manual_endpoint"`), and `created_at`.

### 5.2 Indexes

| Index Name | Target Table & Column | Purpose |
|---|---|---|
| `idx_tickets_category` | `tickets(category)` | Accelerates category filter queries (`GET /tickets?category=...`) |
| `idx_tickets_priority` | `tickets(priority)` | Accelerates priority filter queries (`GET /tickets?priority=...`) |
| `idx_tickets_status` | `tickets(status)` | Accelerates status filter queries (`GET /tickets?status=...`) |
| `idx_tickets_created_at` | `tickets(created_at)` | Supports chronological sorting (`ORDER BY created_at DESC, id ASC`) |
| `idx_classification_logs_ticket_id` | `classification_logs(ticket_id)` | Accelerates audit-log lookups and `ON DELETE CASCADE` scans |

### 5.3 SQLite WAL Pragmas & Connection Lifecycle

Every connection opened by `Database.get_connection()` configures:
- `sqlite3.connect(self.db_path, timeout=5.0, check_same_thread=False)` — allows FastAPI/AnyIO worker threads to open short-lived per-operation connections safely without cross-thread connection sharing.
- `PRAGMA journal_mode=WAL;` — enables Write-Ahead Logging so concurrent `GET` readers never block `POST`/`PUT` writers and vice versa.
- `PRAGMA busy_timeout=5000;` — retries locked write transactions for up to `5000 ms` instead of failing immediately with `sqlite3.OperationalError: database is locked`.
- `PRAGMA foreign_keys=ON;` — enforces `classification_logs.ticket_id` referential integrity and `ON DELETE CASCADE` cleanup per connection (SQLite resets this pragma to `OFF` on new connections unless explicitly enabled).

---

## 6. Key Design Decisions & Trade-offs

### 6.1 SQLite WAL vs. External RDBMS (PostgreSQL / MySQL)
- **Decision:** Embed SQLite3 with WAL mode (`src/database.py`), configurable via `TICKETS_DB_PATH` or `create_app(db_path=...)`.
- **Rationale:** Provides zero-setup local execution, single-file persistence, deterministic isolated temporary databases per test case, and sufficient concurrency for multi-agent desktop/team triage without running Docker or external DB daemons.
- **Trade-offs:** Write transactions still serialize at the file lock level, and SQLite lacks native horizontal multi-node clustering. Because all SQL is isolated inside `TicketRepository`, migrating to PostgreSQL via `psycopg`/SQLAlchemy only requires swapping `Database` and `TicketRepository` without touching services or routers.

### 6.2 Deterministic Offline Rule-Based Classifier vs. Live LLM API
- **Decision:** Implement `TicketClassifier` (`src/services/classifier.py`) as a pure, deterministic regex keyword scorer with `2.0x` subject weight, `1.0x` description weight, `[0.30, 0.99]` clamped confidence (`0.35` fallback for `other`), and strict priority ordering (`urgent` > `high` > `low` > `medium`).
- **Rationale:** Guarantees sub-millisecond classification latency, reproducible unit/integration tests, zero token cost, and 100% offline reliability (no external API keys or rate limits). Word-boundary lookarounds (`(?<!\w)...(?!\w)`) prevent substring false positives (e.g., matching `"bug"` without matching `"debug"`).
- **Trade-offs:** Cannot infer intent from unseen synonyms or sarcasm outside `CATEGORY_KEYWORDS` and `PRIORITY_KEYWORDS`. The clean `TicketClassifier.classify(subject, description, ticket_id) -> ClassificationResult` boundary allows plugging in an LLM or embedding hybrid fallback later with zero API contract changes.

### 6.3 Custom `RequestValidationError` -> HTTP 400 vs. FastAPI Default 422
- **Decision:** Register a custom `@app.exception_handler(RequestValidationError)` in `src/main.py` returning HTTP `400 Bad Request` with `{"error": "Validation Error", "detail": "Request validation failed", "details": ...}` instead of FastAPI's default HTTP `422 Unprocessable Entity`.
- **Rationale:** Aligns schema validation failures with `ImportParseError` HTTP `400` responses and standardizes client error handling on `400` for malformed inputs.
- **Trade-offs:** Deviates from OpenAPI/FastAPI's out-of-the-box `422` status convention; mitigated by preserving Pydantic's structured `details` array so `ticketsApi.ts` still surfaces exact field-level validation messages in the UI.

### 6.4 `defusedxml` XXE Prevention & `csv.DictReader.line_num` Physical Line Numbering
- **Decision:** Parse XML payloads exclusively through `defusedxml.ElementTree.fromstring` (`parse_xml()`) and record CSV row numbers via `reader.line_num` (`parse_csv()`).
- **Rationale:** Standard `xml.etree.ElementTree` is vulnerable to XML External Entity (XXE) and DTD entity-expansion attacks; `defusedxml` raises `DefusedXmlException`, which is mapped cleanly to `ImportParseError` -> HTTP `400`. In CSV ingestion, `csv.DictReader` skips empty lines internally; relying on Python's `enumerate()` causes reported error row numbers to drift away from actual file line numbers whenever blank lines appear. Using `reader.line_num` preserves exact physical line numbers in `ImportErrorDetail.row`.
- **Trade-offs:** Adds `defusedxml>=0.7.1` as a minimal runtime dependency and assumes CSV records do not span multi-line quoted values if users mentally map `line_num` to record index rather than physical line (physical line matches text editors and spreadsheets directly).

### 6.5 `classification_overridden` Tracking on Actual Category / Priority Change
- **Decision:** In `TicketService.update_ticket()`, set `classification_overridden = True` only if `"category"` or `"priority"` is supplied in `model_dump(exclude_unset=True)`, is non-null, and differs from `existing.category` or `existing.priority`.
- **Rationale:** Full-object `PUT` payloads (such as `TicketFormModal` submitting all fields when an agent only changes `status` or `assigned_to`) include unchanged `category` and `priority` values. Checking for an actual value delta prevents false override flags while accurately recording true human classification overrides.
- **Trade-offs:** If an agent intentionally confirms a previously auto-classified value without changing it, `classification_overridden` remains `False` (representing "unchanged from classifier output").

---

## 7. Security Considerations

1. **Strict Input Validation & Bounds Enforcement:**
   - All single-ticket writes and bulk-imported rows flow through `TicketCreate` / `TicketUpdate` (`src/models/ticket.py`), enforcing RFC-compliant `EmailStr`, trimmed non-empty `customer_id`/`customer_name`, `1–200` character `subject`, `10–2000` character `description`, strict enum membership, and bounded pagination (`1 <= limit <= 500`, `offset >= 0`).
2. **SQL Injection Mitigation:**
   - All database reads, filters, counts, updates, deletes, and log inserts in `TicketRepository` (`src/repositories/ticket_repository.py`) use parameterized `?` bindings. Even dynamic search filters interpolate only fixed SQL templates (`subject LIKE ? COLLATE NOCASE ...`) while binding user-supplied strings as parameters.
3. **XML Security (XXE / Billion Laughs):**
   - `parse_xml()` (`src/services/importers.py`) delegates XML parsing to `defusedxml.ElementTree.fromstring`, rejecting external entities, DTD declarations, and entity-bomb payloads with HTTP `400`.
4. **CORS & Transport Boundary:**
   - `CORSMiddleware` in `src/main.py` configures `allow_credentials=False` alongside `http://localhost:5173`, `http://127.0.0.1:5173`, and `*` to facilitate local Vite development and API testing. For internet-facing production deployments, Technical Leads should restrict `allow_origins` to explicit trusted SPA domains, place the API behind TLS termination, and enforce authentication/authorization plus rate limiting at the API gateway or FastAPI dependency layer.
5. **Repository Hygiene & Privacy:**
   - `homework-2/.gitignore` excludes `.env`, `*.db`, `*.db-wal`, `*.db-shm`, `.venv/`, `frontend/node_modules/`, `frontend/dist/`, and coverage outputs. Neither source code nor `homework-2/.memory/memory.jsonl` stores credentials, tokens, or machine-local absolute paths.

---

## 8. Performance & Concurrency Considerations

### 8.1 Concurrency Architecture
- **Short-Lived Per-Operation Connections:** Each repository call opens and closes a connection inside `Database.get_connection()`, avoiding long-held transactions or shared mutable connection state across FastAPI worker threads.
- **WAL Read/Write Parallelism:** With `journal_mode=WAL` and `busy_timeout=5000`, concurrent `GET /tickets` queries read consistent snapshots without blocking `POST` / `PUT` writers, while write contention backs off smoothly up to 5 seconds.
- **Verified Multi-Threaded Stress:** Both `test_concurrent_operations_25_simultaneous_requests` (`28` mixed create/list/classify/update operations across `25` worker threads in `tests/test_integration.py`) and `test_perf_concurrent_mixed_workload` (`30` mixed GET/POST requests across `15` worker threads in `tests/test_performance.py`) complete with zero `SQLITE_BUSY` or HTTP 5xx errors.

### 8.2 Query Optimization & Bottlenecks
- **Indexed Filters:** `idx_tickets_category`, `idx_tickets_priority`, `idx_tickets_status`, `idx_tickets_created_at`, and `idx_classification_logs_ticket_id` serve exact filter and audit lookups efficiently.
- **Pagination Caps:** API queries cap `limit <= 500` (`App.tsx` requests `limit=200`), bounding response payload size and memory pressure.
- **Search Scaling Caveat:** The `search` parameter runs case-insensitive wildcard `LIKE '%term%' COLLATE NOCASE` across 5 text columns, which cannot leverage standard B-tree prefix indexes. At large scale (`>50,000` tickets), introducing a SQLite **FTS5** virtual table (or external search index) is the recommended optimization.
- **UI Responsiveness:** `App.tsx` debounces filter changes by `150ms` to coalesce rapid keystrokes in the search box and updates single-ticket rows in place after `POST /tickets/{id}/auto-classify` rather than re-fetching the entire queue.

### 8.3 Verified Performance Benchmarks

Observed results from `homework-2/tests/test_performance.py` against the FastAPI + SQLite WAL stack:

| Benchmark Scenario | Workload Details | Target SLA | Observed Result |
|---|---|---|---|
| **Single Ticket Create** | Average latency across 20 sequential `POST /tickets` calls | `< 50 ms` | **~6.34 ms** |
| **Bulk Import (50 CSV Rows)** | `POST /tickets/import?auto_classify=true` (`demo/sample_tickets.csv`) | `< 2000 ms` | **~430.83 ms** |
| **Filtered List (100 Tickets)** | `GET /tickets?category=technical_issue&priority=high&limit=50` across 100 seeded tickets | `< 100 ms` | **~3.29 ms** |
| **Classifier Throughput** | 100 consecutive `TicketClassifier.classify()` evaluations | `< 500 ms` | **~19.39 ms** |
| **Concurrent Mixed Workload** | 30 simultaneous `GET /tickets` & `POST /tickets?auto_classify=true` across 15 threads | `< 3000 ms` | **~213.97 ms** |
