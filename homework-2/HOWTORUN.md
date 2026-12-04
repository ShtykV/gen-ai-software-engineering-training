# How to Run — Homework 2: Intelligent Customer Support System

Step-by-step, reproducible instructions to set up, run, and test the **Intelligent Customer Support System** (FastAPI + SQLite WAL backend and React + Vite + TypeScript front-end).

---

## 1. Prerequisites

| Tool | Required Version | Verified Version |
|------|------------------|------------------|
| Python | 3.11+ (3.12 recommended) | 3.12.10 |
| Node.js & npm | Node 20+ / npm 10+ | Node 24.13.0 / npm 11.8.0 |
| Git | Any recent version | — |

Verify prerequisites from a terminal:

```bash
python --version
node --version
npm --version
```

All commands below assume your working directory is `homework-2/`.

---

## 2. Backend Setup (FastAPI + SQLite)

### Windows (PowerShell)

```powershell
cd homework-2
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
```

### macOS / Linux

```bash
cd homework-2
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

### Environment Variables (Optional)

| Variable | Default | Description |
|----------|---------|-------------|
| `TICKETS_DB_PATH` | `tickets.db` | Path to the SQLite database file (created automatically in WAL mode) |
| `LOG_LEVEL` | `INFO` | Python logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |

---

## 3. Run the Backend API Server

### Windows (PowerShell)

```powershell
cd homework-2
.\.venv\Scripts\uvicorn src.main:app --reload --host 127.0.0.1 --port 8000
```

### macOS / Linux

```bash
cd homework-2
.venv/bin/uvicorn src.main:app --reload --host 127.0.0.1 --port 8000
```

Once running, verify the API:
- **Health check:** `http://127.0.0.1:8000/health` → `{"status":"ok"}`
- **Interactive Swagger UI:** `http://127.0.0.1:8000/docs`
- **ReDoc:** `http://127.0.0.1:8000/redoc`

---

## 4. Front-End Setup & Run (React + Vite + TypeScript)

Open a **second terminal** in `homework-2/frontend/`:

```bash
cd homework-2/frontend
npm install
npm run dev
```

The Vite dev server starts at **`http://localhost:5173`** and connects to the FastAPI backend at `http://localhost:8000` (configurable via `VITE_API_BASE_URL`).

### Production Type-Check & Build

```bash
cd homework-2/frontend
npm run build
```

Expected: `tsc && vite build` completes with exit code `0` and outputs the bundle to `frontend/dist/`.

---

## 5. Quick Demo: Bulk Import & Auto-Classification

With the backend running on port `8000`, you can seed sample tickets from `homework-2/demo/`:

### Import 50 CSV Tickets with Auto-Classification

```bash
curl -X POST "http://127.0.0.1:8000/tickets/import?auto_classify=true" \
  -F "file=@demo/sample_tickets.csv"
```

### Import 20 JSON Tickets or 30 XML Tickets

```bash
curl -X POST "http://127.0.0.1:8000/tickets/import?auto_classify=true" \
  -F "file=@demo/sample_tickets.json"

curl -X POST "http://127.0.0.1:8000/tickets/import?auto_classify=true" \
  -F "file=@demo/sample_tickets.xml"
```

### Create a Single Ticket with Auto-Classification

```bash
curl -X POST "http://127.0.0.1:8000/tickets?auto_classify=true" \
  -H "Content-Type: application/json" \
  -d '{
    "customer_id": "CUST-9001",
    "customer_email": "alex@example.com",
    "customer_name": "Alex Rivera",
    "subject": "Production down - cannot access admin dashboard",
    "description": "Our entire team cannot login and 2FA reset fails in production.",
    "tags": ["auth", "2fa"],
    "metadata": {
      "source": "web_form",
      "browser": "Chrome 131",
      "device_type": "desktop"
    }
  }'
```

Refresh `http://localhost:5173` in your browser to browse, filter, edit, inspect classification reasoning, or re-run auto-classification on any ticket.

---

## 6. Running the Test Suite & Coverage Gate

All 78 backend tests run against isolated per-test SQLite databases (`tmp_path`), so they never modify your local `tickets.db`.

### Full Suite with Coverage Gate (>85% Required)

**Windows (PowerShell):**
```powershell
cd homework-2
.\.venv\Scripts\pytest --cov=src --cov-report=term-missing --cov-fail-under=85 -v
```

**macOS / Linux:**
```bash
cd homework-2
.venv/bin/pytest --cov=src --cov-report=term-missing --cov-fail-under=85 -v
```

Expected: **78 passed** across 8 test files with **~97.32% total coverage** on `src/`.

### Targeted Test Runs

```bash
# Unit tests for models and classification
.venv/bin/pytest tests/test_ticket_model.py tests/test_categorization.py -v

# Multi-format importer tests (CSV, JSON, XML)
.venv/bin/pytest tests/test_import_csv.py tests/test_import_json.py tests/test_import_xml.py -v

# REST API, integration/concurrency, and performance benchmarks
.venv/bin/pytest tests/test_ticket_api.py tests/test_integration.py tests/test_performance.py -v
```

---

## 7. MCP Memory Plugin Setup (Optional Reproduction)

To reproduce cross-session AI memory using `@modelcontextprotocol/server-memory` and the committed knowledge graph at `homework-2/.memory/memory.jsonl`, follow [docs/memory-setup.md](docs/memory-setup.md).

---

## 8. Troubleshooting

- **Port 8000 or 5173 already in use:** Stop the existing process or pass `--port 8001` to `uvicorn` and set `VITE_API_BASE_URL=http://127.0.0.1:8001` before running `npm run dev`.
- **Fresh database:** Stop the backend and delete `homework-2/tickets.db` (plus any `-wal` / `-shm` sidecar files); restarting `uvicorn` automatically recreates the schema.
- **More details:** See [docs/API_REFERENCE.md](docs/API_REFERENCE.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), and [docs/TESTING_GUIDE.md](docs/TESTING_GUIDE.md).
