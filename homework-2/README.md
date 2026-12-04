# 🎧 Homework 2: Intelligent Customer Support System

> **Author:** Vasyl Shtyk (`ShtykV`)  
> **Course:** GenAI and Agentic AI for Software Engineering  
> **AI Tools & Models:** Google Antigravity (multi-model workflow: Gemini Pro / Flash / primary agent), `@modelcontextprotocol/server-memory`

---

## 📋 Project Overview

The **Intelligent Customer Support System** is a full-stack support ticket management platform built with a layered **FastAPI + SQLite (WAL)** REST API and a responsive **React 18 + Vite + TypeScript** front-end. It supports single and bulk ticket ingestion (**CSV**, **JSON**, and **XML**), deterministic rule-based **auto-classification** with confidence scoring and explainable reasoning, manual override tracking, and persistent cross-session AI memory via the **Model Context Protocol (MCP)**.

### Key Features

- **Full Ticket CRUD & Filtering:** Create, read, update, delete, paginate, and filter tickets by `category`, `priority`, `status`, `assigned_to`, and full-text `search`.
- **Multi-Format Bulk Import (`POST /tickets/import`):** Ingests **CSV** (UTF-8 BOM safe, exact physical line numbers via `csv.DictReader.line_num`), **JSON** (array or `{"tickets": [...]}`), and **XML** (`defusedxml` XXE-safe) with row-level partial-failure reporting.
- **Deterministic Auto-Classification (`POST /tickets/{id}/auto-classify` & `?auto_classify=true`):** Word-boundary regex scoring (`subject` weighted 2.0x vs `description` 1.0x) across 6 categories and 4 priority levels, returning confidence `[0.30, 0.99]`, human-readable reasoning, and matched keywords; logs every decision to `classification_logs` and supports manual override tracking.
- **Strict Validation & Clean HTTP Semantics:** Pydantic v2 validation with whitespace stripping before length checks (`subject` 1–200 chars, `description` 10–2000 chars, RFC email validation) and a custom `RequestValidationError` handler returning HTTP `400 Bad Request`.
- **Responsive Agent Web UI:** React + TypeScript SPA consuming live API endpoints (no hardcoded tickets) with desktop table and mobile card layouts, client-side validation, bulk import summary modal, classification reasoning viewer, and toast notifications.
- **High Test Coverage:** 78 automated tests across 8 test files achieving **97.32%** statement coverage on `src/` (exceeding the `>85%` gate), including 25–30 thread concurrency and performance benchmarks.

---

## 🏗️ System Architecture

```mermaid
flowchart LR
    Agent["Support Agent Browser"] --> UI["React 18 + Vite + TypeScript UI"]
    UI -->|"REST JSON / Multipart"| API["FastAPI App (CORS + 400 Validation Handler)"]
    API --> Router["Tickets Router (/tickets, /health)"]
    Router --> Service["TicketService"]
    Service --> Importers["Multi-Format Importers (CSV / JSON / XML + defusedxml)"]
    Service --> Classifier["Rule-Based TicketClassifier (2x Subject / 1x Description)"]
    Service --> Repo["TicketRepository (Parameterized SQL)"]
    Repo --> DB[("SQLite3 WAL DB (tickets + classification_logs)")]
    MCP["MCP Memory Server (@modelcontextprotocol/server-memory)"] -.->|"Cross-Session Context"| Graph[("homework-2/.memory/memory.jsonl")]
```

For deep-dive component descriptions, Mermaid sequence diagrams, schema details, and architectural trade-offs, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## 🛠️ Tech Stack

| Layer | Technologies |
|-------|--------------|
| **Backend** | Python 3.12, FastAPI, Pydantic v2 (`email-validator`), Uvicorn, SQLite3 (WAL mode), `python-multipart`, `defusedxml` |
| **Front-End** | Node.js 24, React 18, Vite 6, TypeScript 5.6, responsive CSS |
| **Testing** | `pytest`, `pytest-cov` (`--cov-fail-under=85`), `httpx` |
| **AI Memory** | `@modelcontextprotocol/server-memory` (persisted to `homework-2/.memory/memory.jsonl`) |

---

## 📁 Project Structure

```text
homework-2/
├── README.md                      # Developer overview, AI usage & Memory plugin notes
├── HOWTORUN.md                    # Step-by-step setup, run & test guide
├── TASKS.md                       # Assignment specification
├── requirements.txt               # Python dependencies
├── pytest.ini                     # Pytest configuration
├── .memory/
│   └── memory.jsonl               # Sanitized MCP knowledge graph (committed)
├── src/
│   ├── main.py                    # FastAPI app factory, CORS, HTTP 400 handler, /health
│   ├── config.py                  # Settings (TICKETS_DB_PATH, LOG_LEVEL)
│   ├── database.py                # SQLite WAL connection manager & schema init
│   ├── models/
│   │   └── ticket.py              # Pydantic v2 models, enums & validators
│   ├── repositories/
│   │   └── ticket_repository.py   # CRUD, multi-filter search & classification audit logs
│   ├── routers/
│   │   └── tickets.py             # REST endpoints (/tickets, /import, /auto-classify)
│   └── services/
│       ├── classifier.py          # Deterministic keyword & priority classifier
│       ├── importers.py           # CSV (utf-8-sig), JSON, and defusedxml parsers
│       └── ticket_service.py      # Business logic, overrides & status transitions
├── frontend/
│   ├── package.json
│   ├── vite.config.ts
│   └── src/
│       ├── App.tsx                # Root state, filters, modals & toast wiring
│       ├── api/ticketsApi.ts      # Typed REST client
│       ├── types/ticket.ts        # Shared TypeScript interfaces & enums
│       ├── styles/app.css         # Responsive desktop table + mobile card layout
│       └── components/            # FilterBar, TicketList, TicketFormModal, TicketDetailModal, ImportModal, Toast
├── tests/
│   ├── conftest.py                # Isolated per-test SQLite WAL database fixtures
│   ├── fixtures/                  # Compact valid/invalid CSV, JSON, XML test fixtures
│   ├── test_ticket_model.py       # 13 model validation tests
│   ├── test_categorization.py     # 21 classifier & repository tests
│   ├── test_import_csv.py         # 7 CSV importer tests
│   ├── test_import_json.py        # 6 JSON importer tests
│   ├── test_import_xml.py         # 6 XML & XXE security tests
│   ├── test_ticket_api.py         # 15 REST API endpoint tests
│   ├── test_integration.py        # 5 end-to-end & 25-thread concurrency tests
│   └── test_performance.py        # 5 latency & throughput benchmark tests
├── demo/
│   ├── sample_tickets.csv         # 50 valid sample tickets
│   ├── sample_tickets.json        # 20 valid sample tickets
│   ├── sample_tickets.xml         # 30 valid sample tickets
│   └── invalid_tickets.{csv,json,xml}
└── docs/
    ├── API_REFERENCE.md           # Full REST API & cURL reference (API Consumers)
    ├── ARCHITECTURE.md            # Layered design & sequence diagrams (Tech Leads)
    ├── TESTING_GUIDE.md           # Test pyramid, checklist & benchmarks (QA Engineers)
    ├── memory-setup.md            # MCP memory plugin installation & workflow
    └── screenshots/               # UI, test coverage, AI prompt & memory evidence
```

---

## 🚀 Quick Start & Running Tests

Full setup instructions (Windows PowerShell & macOS/Linux) are in [HOWTORUN.md](HOWTORUN.md).

```bash
# 1. Backend setup & server (from homework-2/)
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt      # macOS/Linux: .venv/bin/pip
.venv/Scripts/uvicorn src.main:app --reload --port 8000

# 2. Front-end dev server (from homework-2/frontend/)
npm install
npm run dev                                        # Opens http://localhost:5173

# 3. Run full test suite with >85% coverage gate (from homework-2/)
.venv/Scripts/pytest --cov=src --cov-report=term-missing --cov-fail-under=85 -v
```

---

## 📚 Multi-Level Documentation

| Document | Target Audience | Key Contents |
|----------|-----------------|--------------|
| [README.md](README.md) | Developers | Overview, Mermaid architecture diagram, structure, AI usage, Memory plugin |
| [HOWTORUN.md](HOWTORUN.md) | Developers / Reviewers | Reproducible setup, run, demo import, and test commands |
| [docs/API_REFERENCE.md](docs/API_REFERENCE.md) | API Consumers | All 8 endpoints, schemas, enums, error formats, and `curl` examples |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Technical Leads | High-level & sequence Mermaid diagrams, DB schema, design trade-offs, security |
| [docs/TESTING_GUIDE.md](docs/TESTING_GUIDE.md) | QA Engineers | Mermaid test pyramid, 78-test inventory, QA checklist, benchmark table |
| [docs/memory-setup.md](docs/memory-setup.md) | AI Workflow Users | `@modelcontextprotocol/server-memory` setup, graph entities, recall workflow |

---

## 🧠 Memory Plugin

This project uses the official **[`@modelcontextprotocol/server-memory`](https://github.com/modelcontextprotocol/servers/tree/main/src/memory)** MCP server configured in Google Antigravity, storing a sanitized knowledge graph in [`homework-2/.memory/memory.jsonl`](.memory/memory.jsonl).

- **What is stored:** 9 durable entities (`Homework2_Project`, `Homework2_TechStack`, `Homework2_TicketModel`, `Homework2_ClassificationRules`, `Homework2_ImportFormats`, `Homework2_ImplementationPlan`, `Homework2_WorkflowProtocol`, `Homework2_RunAndTest`, `Homework2_PitfallsAndFixes`) linked by explicit relations.
- **Cross-session workflow:** Each implementation task (Tasks 1–7) ran in a fresh Antigravity session that loaded project context via `read_graph`, executed the next `PENDING` task from the plan, and persisted new observations (test counts, benchmarks, pitfalls/fixes) back to `.memory/memory.jsonl` without re-pasting specifications.
- **Hygiene:** Zero secrets, zero API keys, and zero machine-local absolute paths are stored in `.memory/memory.jsonl` or `docs/memory-setup.md`.
- **Setup & reproduction guide:** See [docs/memory-setup.md](docs/memory-setup.md).

---

## 🤖 AI Usage Documentation

### Context-Model-Prompt (CMP) Framework

1. **Context:** Every session grounded itself by reading the MCP knowledge graph (`read_graph`), `TASKS.md`, and the task-specific section of `docs/superpowers/plans/2026-12-04-homework-2-plan.md`, keeping context focused and accurate across sessions.
2. **Model Selection (Multi-Model Strategy):** Different AI models were deliberately assigned based on task complexity and document audience:

| Deliverable / Phase | AI Model Role | Rationale |
|---------------------|---------------|-----------|
| `docs/ARCHITECTURE.md` | **Pro** (high-reasoning model) | Deep system design synthesis, trade-off analysis, and multi-actor Mermaid sequence diagrams |
| `docs/API_REFERENCE.md` | **Flash** (fast structured model) | High-throughput, schema-accurate endpoint tables, JSON payloads, and `curl` snippets |
| `docs/TESTING_GUIDE.md` | **Flash** (fast structured model) | Structured test inventory, QA checklists, Mermaid test pyramid, and benchmark tables |
| `README.md`, `HOWTORUN.md` & Core Implementation (Tasks 1–6) | **Primary Agent Model** | End-to-end TDD execution, repository integration, live browser verification, and orchestration |

3. **Prompting & Iterative Verification:**
   - Used strict TDD prompts (write failing tests first → verify failure → implement minimal passing code → verify full suite with `--cov-fail-under=85`).
   - Verified every generated artifact directly against runtime execution (`pytest`, `tsc && vite build`, live FastAPI + Vite browser walkthrough).

### Pitfalls Discovered & Manually Verified Fixes

| Issue Discovered | Root Cause | Fix & Verification |
|------------------|------------|--------------------|
| CSV error row numbers drifted after blank lines | `csv.DictReader` skips blank lines internally, making `enumerate()` disagree with physical lines | Switched `parse_csv` to use `reader.line_num`; verified in `tests/test_import_csv.py` |
| False `classification_overridden=True` on status-only full `PUT` | Marking override whenever `category`/`priority` appeared in payload even if unchanged | Updated `TicketService.update_ticket` to flag override only when values actually differ from existing ticket; verified in `tests/test_ticket_api.py` |
| TypeScript error on `import.meta.env` during `npm run build` | Missing Vite client type reference | Added `frontend/src/vite-env.d.ts` with `/// <reference types="vite/client" />`; verified `tsc && vite build` passes with 0 errors |
| SQLite lock errors under heavy concurrent writes | Default rollback journal mode blocks simultaneous readers/writers | Enabled `PRAGMA journal_mode=WAL; PRAGMA busy_timeout=5000; PRAGMA foreign_keys=ON;`; verified with 25–30 concurrent threads in `tests/test_integration.py` and `tests/test_performance.py` |

---

## 📸 Verification Screenshots

| Artifact | Screenshot |
|----------|------------|
| **Live React UI (20 auto-classified tickets)** | ![UI Screenshot](docs/screenshots/ui.png) |
| **Pytest Coverage Report (97.32% across 78 tests)** | ![Test Coverage](docs/screenshots/test_coverage.png) |
| **MCP Memory Plugin Active** | ![Memory Plugin Active](docs/screenshots/memory_plugin_active.png) |
| **Stored Knowledge Graph Entries** | ![Memory Entries](docs/screenshots/memory_entries.png) |
| **Cross-Session Memory Recall** | ![Memory Recall](docs/screenshots/memory_recall.png) |
| **Multi-Model Documentation Generation** | ![Multi-Model Docs Generation](docs/screenshots/docs_multi-model-generation.png) |
| **AI Prompt & Workflow** | ![AI Prompt](docs/screenshots/ai-prompt.png) |

---

<div align="center">

*Completed by Vasyl Shtyk for the GenAI and Agentic AI for Software Engineering course.*

</div>
