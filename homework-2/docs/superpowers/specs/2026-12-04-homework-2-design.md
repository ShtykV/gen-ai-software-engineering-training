# Homework 2: Intelligent Customer Support System — Design Document

**Author:** Vasyl Shtyk  
**Date:** 2026-12-04  
**Branch:** `homework-2-submission`  
**Scope:** Self-contained inside `homework-2/`

---

## 1. Intent & Why

Build a complete, production-style **Intelligent Customer Support System** fulfilling every requirement in `homework-2/TASKS.md` and `AGENTS.md`:
- Multi-format support ticket ingestion (CSV, JSON, XML) with strict validation and partial-failure reporting.
- Automatic rule-based ticket categorization and priority assignment with explainable reasoning, confidence scores, manual override support, and decision logging.
- Responsive web UI for support agents to manage tickets end-to-end against the live REST API.
- High-confidence automated test suite (>85% coverage) covering API, validation, all three parsers, classification, integration (including 20+ concurrent requests), and performance benchmarks.
- Multi-level documentation for developers, API consumers, technical leads, and QA engineers (with ≥3 Mermaid diagrams).
- Persistent AI memory plugin (`@modelcontextprotocol/server-memory`) configured, populated with ≥5 durable project entries, recalled in a fresh session, and committed with evidence.

---

## 2. Goals, Non-Goals, and Anti-Goals

### Goals
- Satisfy all 7 tasks and all 5 deliverable categories in `homework-2/TASKS.md`.
- Keep all code, tests, docs, sample data, and memory artifacts self-contained under `homework-2/`.
- Achieve >85% backend test coverage with `pytest --cov`.
- Provide a clean, responsive, genuinely usable agent UI with zero hardcoded ticket data.
- Demonstrate real cross-session memory persistence via MCP memory server.

### Non-Goals
- External LLM API calls for ticket classification (must work deterministically offline without API keys or external network dependencies).
- User authentication / RBAC / multi-tenancy (not requested in `TASKS.md`).
- Production deployment to cloud infrastructure or Docker orchestration (local dev setup via `HOWTORUN.md` is sufficient).

### Anti-Goals (What Would Make This a Failure)
- Hardcoded mock tickets in the React UI instead of live REST API calls.
- Failing on malformed CSV/JSON/XML with unhandled 500 errors instead of structured 400/partial-import responses.
- Coverage below 85% or missing any of the 8 required test modules.
- Committing secrets, `.venv/`, `node_modules/`, build artifacts, or machine-local absolute paths in memory/config files.
- Touching repository files outside `homework-2/` (user-local IDE MCP configuration for Task 7 is an IDE setup step, not a repository edit).

---

## 3. Constraints

- **Repository rules (`AGENTS.md`):**
  - Work strictly on branch `homework-2-submission`, PR into personal fork's `main`, reviewer `Alexey-Popov`.
  - Include `README.md` (with author name `Vasyl Shtyk`, AI usage documentation, and Memory Plugin section), `HOWTORUN.md`, `docs/screenshots/`, and `demo/`.
- **Local runtime environment:** Python 3.12.10, Node.js v24.13.0, npm 11.8.0 (Windows).
- **HTTP & API contract:** Must match `TASKS.md` endpoints, field names, enums, length limits, and HTTP status codes (`201`, `200`, `204`/`200`, `400`/`422`, `404`).

---

## 4. Approaches Considered

| Approach | Summary | Trade-offs |
|---|---|---|
| **Approach A (Chosen)** | **FastAPI + Pydantic v2 + SQLite (WAL) + React (Vite + TypeScript) + `@modelcontextprotocol/server-memory`** | Layered backend with real SQLite persistence (safe under 20+ concurrent requests), fast in-memory SQLite for tests, natural fit for `pytest` test file names, clean typed React UI, and committable local JSONL knowledge-graph memory via official MCP server. Requires configuring MCP server in Antigravity. |
| Approach B | FastAPI + In-Memory store (JSON dump) + React (Vite + JS) + MCP Memory | Less boilerplate, but requires manual locking for concurrent writes and is less realistic for persistence and audit logs. |
| Approach C | Same stack as A, but `claude-mem` (Claude Code) for Task 7 | Requires switching out of Antigravity for Task 7 instead of using native MCP integration inside the primary tool. |

**Why Approach A was chosen:** The user selected Approach A for its clean alignment with `pytest`, reliable concurrency under SQLite WAL, typed React UI, and self-contained committable MCP memory.

---

## 5. Architecture & Detailed Design

### 5.1 Directory Structure (`homework-2/`)

```text
homework-2/
├── .gitignore
├── .memory/
│   └── memory.jsonl                 # Knowledge-graph memory persisted by MCP server (no secrets/abs paths)
├── README.md                        # Developer docs + AI usage + Memory plugin section
├── HOWTORUN.md                      # Step-by-step setup, run, test instructions
├── requirements.txt                 # Python backend & test dependencies
├── pytest.ini                       # Pytest & coverage configuration
├── src/
│   ├── __init__.py
│   ├── main.py                      # FastAPI app factory, CORS, lifespan, exception handlers
│   ├── config.py                    # Settings (DB path, logging)
│   ├── database.py                  # SQLite connection/session manager (WAL mode, schema init)
│   ├── models/
│   │   ├── __init__.py
│   │   └── ticket.py                # Pydantic v2 models, enums, validation rules
│   ├── repositories/
│   │   ├── __init__.py
│   │   └── ticket_repository.py     # SQLite CRUD, filtering, classification log storage
│   ├── services/
│   │   ├── __init__.py
│   │   ├── classifier.py            # Rule-based auto-classification & priority engine
│   │   ├── importers.py             # CSV, JSON, XML parsers + bulk import orchestrator
│   │   └── ticket_service.py        # Business logic connecting repo + classifier + importers
│   └── routers/
│       ├── __init__.py
│       └── tickets.py               # REST endpoints (/tickets, /tickets/import, /tickets/{id}/auto-classify)
├── frontend/                        # React + Vite + TypeScript app
│   ├── package.json
│   ├── vite.config.ts
│   ├── tsconfig.json
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── App.tsx
│       ├── api/ticketsApi.ts        # Typed HTTP client for FastAPI
│       ├── types/ticket.ts          # TS interfaces matching backend schema
│       ├── components/              # TicketList, FilterBar, TicketFormModal, TicketDetailModal, ImportModal, Toast
│       └── styles/                  # Responsive CSS (desktop & mobile)
├── tests/
│   ├── conftest.py                  # Isolated test DB + FastAPI TestClient / AsyncClient fixtures
│   ├── test_ticket_api.py           # 11+ API endpoint tests
│   ├── test_ticket_model.py         # 9+ Pydantic/model validation tests
│   ├── test_import_csv.py           # 6+ CSV import tests
│   ├── test_import_json.py          # 5+ JSON import tests
│   ├── test_import_xml.py           # 5+ XML import tests
│   ├── test_categorization.py       # 10+ classification & priority tests
│   ├── test_integration.py          # 5+ E2E workflows (lifecycle, bulk+classify, 20+ concurrent, combined filters)
│   ├── test_performance.py          # 5+ benchmark tests
│   └── fixtures/                    # Valid & invalid CSV/JSON/XML test fixtures
├── demo/
│   ├── sample_tickets.csv           # 50 realistic tickets
│   ├── sample_tickets.json          # 20 realistic tickets
│   ├── sample_tickets.xml           # 30 realistic tickets
│   ├── invalid_tickets.csv          # Malformed / invalid rows
│   ├── invalid_tickets.json         # Malformed JSON / schema errors
│   └── invalid_tickets.xml          # Malformed XML / missing required fields
└── docs/
    ├── API_REFERENCE.md             # API consumers doc (cURL, schemas, errors)
    ├── ARCHITECTURE.md              # Technical leads doc (Mermaid arch + sequence diagrams, trade-offs)
    ├── TESTING_GUIDE.md             # QA engineers doc (Mermaid test pyramid, checklist, benchmarks)
    ├── memory-setup.md              # Task 7 setup, MCP config snippet, reproduction steps
    └── screenshots/
        ├── test_coverage.png
        ├── ui.png
        ├── memory_plugin_active.png
        ├── memory_entries.png
        └── memory_recall.png
```

### 5.2 Data Model & Validation

Matches `TASKS.md` exactly:
- `id`: UUID v4 string (auto-generated on create)
- `customer_id`: non-empty string
- `customer_email`: validated email (`EmailStr` via `email-validator`)
- `customer_name`: non-empty string
- `subject`: string, length 1–200 chars (trimmed)
- `description`: string, length 10–2000 chars (trimmed)
- `category`: enum `account_access | technical_issue | billing_question | feature_request | bug_report | other` (default: `other` when omitted and `auto_classify=false`)
- `priority`: enum `urgent | high | medium | low` (default: `medium` when omitted and `auto_classify=false`)
- `status`: enum `new | in_progress | waiting_customer | resolved | closed` (default: `new`)
- `created_at`, `updated_at`: UTC ISO-8601 timestamps
- `resolved_at`: nullable UTC ISO-8601 timestamp (auto-set when status transitions to `resolved` or `closed` if not already set; cleared if reopened)
- `assigned_to`: nullable string
- `tags`: list of strings (default `[]`)
- `metadata`: object `{ source: web_form | email | api | chat | phone, browser: string, device_type: desktop | mobile | tablet }` (sensible defaults if omitted on simple creates, validated when provided)

**Classification fields stored on Ticket:**
- `classification_confidence`: `float | None` (0.0–1.0)
- `classification_reasoning`: `str | None`
- `classification_keywords`: `list[str]` (default `[]`)
- `classification_overridden`: `bool` (default `False`, set to `True` when user manually updates `category` or `priority` via `PUT /tickets/{id}`)

**Classification Audit Log (`classification_logs` table):**
- `id`, `ticket_id`, `category`, `priority`, `confidence`, `reasoning`, `keywords_json`, `triggered_by` (`auto_on_create` | `manual_endpoint` | `bulk_import`), `created_at`.
- Also logged via Python `logging` (`INFO` level structured log line) for every classification decision.

### 5.3 REST API Contract

| Method | Endpoint | Behavior & Status Codes |
|---|---|---|
| `GET` | `/health` | Health check (`200`) |
| `POST` | `/tickets` | Create ticket. Supports optional query param or body flag `auto_classify: bool = false`. Returns `201 Created` with full ticket. Validation errors return `400 Bad Request` (custom handler normalizing FastAPI/Pydantic validation errors to clean JSON with `detail` & `errors`). |
| `POST` | `/tickets/import` | Multipart file upload (`file`) + optional query param `auto_classify: bool = false` (also supports raw body with `Content-Type: text/csv`, `application/json`, `application/xml` or `format` param). Detects format by file extension / content-type. Returns `200 OK` (or `201`) with `{ total, successful, failed, imported_ids, errors: [{ row, field, message }] }`. Returns `400 Bad Request` for unsupported format or completely unparseable/malformed file with meaningful error message. |
| `GET` | `/tickets` | List tickets with optional query filters: `category`, `priority`, `status`, `assigned_to`, `search` (matches subject/description/customer), `limit`, `offset`. Returns `200 OK` with `{ items, total, limit, offset }`. |
| `GET` | `/tickets/{id}` | Return single ticket (`200 OK`) or `404 Not Found`. |
| `PUT` | `/tickets/{id}` | Update ticket fields (partial or full update). Manual changes to `category` or `priority` set `classification_overridden = True`. Returns `200 OK` or `404`/`400`. |
| `DELETE` | `/tickets/{id}` | Delete ticket and its classification logs. Returns `204 No Content` (or `404`). |
| `POST` | `/tickets/{id}/auto-classify` | Run auto-classifier on ticket (accepts optional `force: bool = True` to re-classify even if manually overridden). Updates ticket's category, priority, confidence, reasoning, keywords; resets `classification_overridden = False`; logs decision. Returns `200 OK` with `{ ticket_id, category, priority, confidence, reasoning, keywords_found }`. Returns `404` if ticket not found. |

*Note on validation error status code (builder call):* `TASKS.md` mentions `400` for validation/bad request errors. FastAPI defaults to `422` for Pydantic errors; we will register a custom `RequestValidationError` handler returning `400 Bad Request` with a clear `{ "error": "Validation Error", "details": [...] }` body so both `TASKS.md` and API consumers get consistent `400` responses.

### 5.4 Auto-Classification Engine

Deterministic, explainable rule-based classifier operating on normalized `subject` (weighted 2x) + `description` (weighted 1x):
- **Category keyword dictionaries:**
  - `account_access`: login, password, 2fa, mfa, locked out, sign in, reset password, authentication, unauthorized, access denied, can't access, cannot access, account locked
  - `bug_report`: steps to reproduce, repro, reproduction, expected behavior, actual behavior, defect, regression, broken after update, stack trace
  - `technical_issue`: crash, error, 500, timeout, freeze, slow, exception, outage, production down, not loading, failed to connect, latency, bug
  - `billing_question`: invoice, payment, refund, charge, billing, subscription, credit card, receipt, overcharged, pricing, cancel plan
  - `feature_request`: feature request, enhancement, suggestion, would be nice, please add, support for, dark mode, export to, wish list, improvement
  - `other`: fallback when no category keywords match (confidence ~0.30–0.40)
- **Priority rules (strictly matching `TASKS.md`):**
  - `urgent`: "can't access", "cannot access", "critical", "production down", "security", "data breach", "system down", "outage"
  - `high`: "important", "blocking", "asap", "urgent", "blocker", "immediately", "broken"
  - `low`: "minor", "cosmetic", "suggestion", "typo", "nice to have", "low priority"
  - `medium`: default when no urgent/high/low indicators match
- **Confidence score (0.0–1.0):**
  - Computed from matched keyword count, subject match bonus, and margin between top category score and second-best category score (clamped to `[0.30, 0.99]`).
- **Reasoning string:** Human-readable explanation listing matched category keywords, priority trigger phrases, and whether defaults were applied.

### 5.5 Front-End Application (`homework-2/frontend/`)

- **Tech:** React 18 + Vite + TypeScript, clean modern CSS (CSS variables, responsive grid/flexbox for desktop and mobile — no heavy UI framework bloat).
- **Features:**
  1. **Header & Stats bar:** Total tickets, counts by priority/status, quick actions (`+ New Ticket`, `Bulk Import`).
  2. **Filter Bar:** Filter by `category`, `priority`, `status`, and text search, plus `Reset Filters`.
  3. **Ticket Table / Card List:** Responsive (table on desktop, stacked cards on mobile) with color-coded badges for priority, category, status, and confidence indicator; quick actions (View, Auto-Classify, Edit, Delete).
  4. **Create / Edit Ticket Modal:** Client-side validation matching backend rules (email format, subject 1–200 chars, description 10–2000 chars, enum selects, metadata fields, optional `Auto-classify on create` checkbox).
  5. **Ticket Detail Modal/Drawer:** Full ticket info, metadata (`source`, `browser`, `device_type`), tags, classification result card (category, priority, confidence progress bar, reasoning, matched keywords, overridden badge), and one-click `Run Auto-Classify` button.
  6. **Bulk Import Modal:** File picker / drag-and-drop for `.csv`, `.json`, `.xml`, `Auto-classify imported tickets` toggle, and rich result summary (total, successful, failed, expandable row-level error table).
  7. **Toast Notifications:** Clear success and error feedback for every API call.

### 5.6 Testing & Performance (`homework-2/tests/`)

- `pytest` + `pytest-cov` + `httpx` (`TestClient` / `AsyncClient`), enforcing `--cov=src --cov-fail-under=85`.
- Exact 8 test modules matching `TASKS.md`:
  1. `test_ticket_api.py` (≥11 tests: CRUD, 404s, validation 400s, filters, auto-classify endpoint, auto_classify on create)
  2. `test_ticket_model.py` (≥9 tests: email, subject/description bounds, enums, metadata, timestamps, defaults)
  3. `test_import_csv.py` (≥6 tests: valid 50-row import, partial errors, malformed CSV, empty file, auto-classify flag, missing columns)
  4. `test_import_json.py` (≥5 tests: valid array, wrapped object, malformed JSON, invalid items, empty array)
  5. `test_import_xml.py` (≥5 tests: valid XML, malformed XML, missing required tags, invalid enum values, empty root)
  6. `test_categorization.py` (≥10 tests: all 6 categories, all 4 priorities, confidence bounds, reasoning/keywords, manual override)
  7. `test_integration.py` (≥5 tests: full ticket lifecycle, bulk import + auto-classify, 20+ concurrent requests via ThreadPoolExecutor/asyncio, combined category+priority+status filtering, delete cascade)
  8. `test_performance.py` (≥5 tests: single create latency, 50-ticket CSV import speed, 100-ticket list/filter latency, classification throughput, concurrent read/write throughput)

### 5.7 Task 7: Memory Plugin (`@modelcontextprotocol/server-memory`)

- Configure `@modelcontextprotocol/server-memory` via `npx -y @modelcontextprotocol/server-memory` with `MEMORY_FILE_PATH` pointing to `homework-2/.memory/memory.jsonl` in Antigravity's user-level MCP config (IDE-level setup, not a repo edit outside `homework-2/`), and document a sanitized relative-path snippet in `homework-2/docs/memory-setup.md` with no machine-local absolute paths.
- **Human-in-the-loop checkpoints:**
  1. Register `@modelcontextprotocol/server-memory` in Antigravity MCP settings and reload/confirm tools are active.
  2. Populate ≥5 durable project entities/observations during implementation:
  1. `Homework2_TechStack` (FastAPI + SQLite WAL + React/Vite/TS + pytest)
  2. `Homework2_TicketModel` (schema constraints, enums, custom 400 validation handler, classification fields)
  3. `Homework2_ClassificationRules` (6 categories, 4 priority keyword rules, confidence scoring, manual override)
  4. `Homework2_ImportFormats` (CSV/JSON/XML parser edge cases, partial failure reporting)
  5. `Homework2_RunAndTest` (local run commands, Vite proxy, pytest coverage command)
  6. `Homework2_PitfallsAndFixes` (any real pitfalls encountered during implementation, e.g. CORS, SQLite WAL concurrency, XML parsing)
  3. Verify recall in a fresh Antigravity session (checkpoint where user opens a new chat, asks the agent to recall Homework 2 context from memory, and captures screenshot evidence).
- **Screenshots (`docs/screenshots/`):**
  - `ui.png`: captured from the live running FastAPI + React app (via browser screenshot or user capture).
  - `test_coverage.png`: captured from the real `pytest --cov` terminal/HTML report output.
  - `memory_plugin_active.png`, `memory_entries.png`, `memory_recall.png`: user-captured IDE screenshots during the Task 7 checkpoints.
- Commit `homework-2/.memory/memory.jsonl`, `homework-2/docs/memory-setup.md`, and screenshots in `homework-2/docs/screenshots/`.

### 5.8 Multi-Level Documentation

- `homework-2/README.md` — Developers (overview, Mermaid architecture diagram, setup, tests, structure, AI usage documentation, Memory Plugin section, author `Vasyl Shtyk`).
- `homework-2/HOWTORUN.md` — Reproducible step-by-step setup, backend/frontend run, and test instructions.
- `homework-2/docs/API_REFERENCE.md` — API Consumers (all endpoints, request/response JSON, error formats, cURL examples).
- `homework-2/docs/ARCHITECTURE.md` — Technical Leads (Mermaid component architecture + Mermaid sequence diagrams for bulk import & auto-classification, design decisions & trade-offs, security & performance).
- `homework-2/docs/TESTING_GUIDE.md` — QA Engineers (Mermaid test pyramid, how to run tests & coverage, fixtures/sample data map, manual QA checklist, performance benchmark results table).
- Note on `TASKS.md` requirement "Use different AI models for different doc types": we can delegate documentation generation to subagents with different models (`flash`, `pro`, `inherit`) and document which model generated each doc in `README.md`.

---

## 6. Left to the Builder

- Exact SQL table column types/indexes and WAL pragma tuning in `database.py`.
- Exact keyword weights and confidence calibration formula within the documented `[0.30, 0.99]` bounds.
- Visual polish, color palette, and component styling details in the React frontend.
- Exact test assertions and benchmark thresholds (realistic for local Windows CI/dev machine).
