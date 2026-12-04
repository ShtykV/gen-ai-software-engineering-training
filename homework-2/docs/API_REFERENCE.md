# API Reference — Intelligent Customer Support System

**Version:** `1.0.0`  
**Framework:** FastAPI (OpenAPI 3.1)

This document is the consumer reference for the Intelligent Customer Support System REST API, covering all ticket management, bulk ingestion, and rule-based auto-classification endpoints.

---

## 1. Overview

| Item | Value |
| :--- | :--- |
| **Base URL** | `http://localhost:8000` |
| **Interactive Swagger UI** | `http://localhost:8000/docs` |
| **ReDoc Documentation** | `http://localhost:8000/redoc` |
| **OpenAPI JSON Schema** | `http://localhost:8000/openapi.json` |

### CORS Configuration

The API configures Cross-Origin Resource Sharing (`CORSMiddleware`) with:

- **Allowed Origins:** `http://localhost:5173`, `http://127.0.0.1:5173`, `*`
- **Allow Credentials:** `false`
- **Allowed Methods:** `*` (all HTTP methods)
- **Allowed Headers:** `*` (all request headers)

### Content Types

- **Standard API Requests & Responses:** `application/json` (UTF-8)
- **Bulk Import (`POST /tickets/import`):**
  - `multipart/form-data` using form field `file`
  - Raw request body using `text/csv`, `application/csv`, `application/vnd.ms-excel`, `application/json`, `text/json`, `application/xml`, or `text/xml` (or any body paired with the `?format=` query parameter)

---

## 2. Endpoint Summary

| Method | Path | Description | Success Status |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Service health check | `200 OK` |
| `POST` | `/tickets` | Create a single support ticket | `201 Created` |
| `POST` | `/tickets/import` | Bulk-import tickets from CSV, JSON, or XML | `200 OK` |
| `GET` | `/tickets` | List tickets with filtering and pagination | `200 OK` |
| `GET` | `/tickets/{ticket_id}` | Retrieve a single ticket by ID | `200 OK` |
| `PUT` | `/tickets/{ticket_id}` | Update an existing ticket (partial or full) | `200 OK` |
| `DELETE` | `/tickets/{ticket_id}` | Delete a ticket and its classification logs | `204 No Content` |
| `POST` | `/tickets/{ticket_id}/auto-classify` | Run rule-based auto-classification on a ticket | `200 OK` |

---

## 3. Detailed Endpoint Reference

### `GET /health`

Verifies that the API service is running.

- **Query Parameters:** None
- **Request Body:** None
- **Status Codes:**
  - `200 OK`: Service is healthy.

**Response Example (`200 OK`):**

```json
{
  "status": "ok"
}
```

**`curl` Example:**

```bash
curl -s http://localhost:8000/health
```

---

### `POST /tickets`

Creates a new support ticket and optionally runs deterministic rule-based auto-classification.

- **Query Parameters:**

| Name | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `auto_classify` | `boolean` | No | `false` | When `true` (or when `auto_classify: true` is set in the JSON body), runs the classifier on creation to populate `category`, `priority`, `classification_confidence`, `classification_reasoning`, and `classification_keywords`. |

- **Request Body Schema:** [`TicketCreate`](#ticketcreate)
  - When auto-classification is disabled, omitted `category` defaults to `"other"` and omitted `priority` defaults to `"medium"`.
  - When auto-classification is enabled (`?auto_classify=true` or body `auto_classify: true`), the classifier determines `category` and `priority`, overriding any values supplied in the request body.
  - If `status` is `"resolved"` or `"closed"`, `resolved_at` is set to the creation timestamp.
- **Status Codes:**
  - `201 Created`: Ticket created successfully.
  - `400 Bad Request`: Request validation failed (missing required fields, invalid email, length bounds violated, or invalid enum value).

**Request Body Example:**

```json
{
  "customer_id": "CUST-1042",
  "customer_email": "alice.martin@example.com",
  "customer_name": "Alice Martin",
  "subject": "Cannot sign in after password reset",
  "description": "I reset my password twice today, but the login page still rejects my credentials with an authentication error.",
  "tags": ["login", "sso"],
  "metadata": {
    "source": "web_form",
    "browser": "Chrome 128",
    "device_type": "desktop"
  }
}
```

**Response Example (`201 Created` with `?auto_classify=true`):**

```json
{
  "id": "b6d9b8b4-7a2b-4d4a-9f63-1e2f8f7c3c11",
  "customer_id": "CUST-1042",
  "customer_email": "alice.martin@example.com",
  "customer_name": "Alice Martin",
  "subject": "Cannot sign in after password reset",
  "description": "I reset my password twice today, but the login page still rejects my credentials with an authentication error.",
  "category": "account_access",
  "priority": "high",
  "status": "new",
  "created_at": "2026-12-04T08:15:00.123456Z",
  "updated_at": "2026-12-04T08:15:00.123456Z",
  "resolved_at": null,
  "assigned_to": null,
  "tags": ["login", "sso"],
  "metadata": {
    "source": "web_form",
    "browser": "Chrome 128",
    "device_type": "desktop"
  },
  "classification_confidence": 0.85,
  "classification_reasoning": "Matched account_access keywords: password, login, authentication.",
  "classification_keywords": ["password", "login", "authentication"],
  "classification_overridden": false
}
```

**`curl` Example:**

```bash
curl -X POST "http://localhost:8000/tickets?auto_classify=true" \
  -H "Content-Type: application/json" \
  -d '{
    "customer_id": "CUST-1042",
    "customer_email": "alice.martin@example.com",
    "customer_name": "Alice Martin",
    "subject": "Cannot sign in after password reset",
    "description": "I reset my password twice today, but the login page still rejects my credentials with an authentication error.",
    "tags": ["login", "sso"],
    "metadata": {
      "source": "web_form",
      "browser": "Chrome 128",
      "device_type": "desktop"
    }
  }'
```

---

### `POST /tickets/import`

Bulk-imports support tickets from CSV, JSON, or XML via either a `multipart/form-data` file upload or a raw request body. Valid records are persisted even when other records in the same payload fail validation.

- **Query Parameters:**

| Name | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `auto_classify` | `boolean` | No | `false` | When `true`, runs auto-classification on every successfully parsed ticket during import. |
| `format` | `string` | No | `null` | Explicit format override: `csv`, `json`, or `xml` (case-insensitive). When omitted, format is inferred from the uploaded filename extension or `Content-Type` header. |

- **Request Body:**
  - **Multipart Upload:** `multipart/form-data` with field `file`.
  - **Raw Body Upload:** Raw CSV, JSON, or XML bytes with an appropriate `Content-Type` header (or `?format=csv|json|xml`).
- **Status Codes:**
  - `200 OK`: Payload parsed; returns [`ImportSummary`](#importsummary) with `total`, `successful`, `failed`, `imported_ids`, and per-row `errors`.
  - `400 Bad Request`: Structural/parse error (empty payload, unsupported format, invalid UTF-8, missing required CSV headers, malformed JSON/XML, unsafe XML/XXE attempt, or zero ticket records).

**Response Example (`200 OK` with partial failure):**

```json
{
  "total": 3,
  "successful": 2,
  "failed": 1,
  "imported_ids": [
    "c1a0e6f8-3b7d-4e92-a3e1-9a14f6c8d201",
    "d4f2a9c1-8e55-4b11-9c77-3b82e1a4f902"
  ],
  "errors": [
    {
      "row": 3,
      "field": "customer_email",
      "message": "value is not a valid email address: An email address must have an @-sign."
    }
  ]
}
```

**`curl` Example — Multipart File Upload:**

```bash
curl -X POST "http://localhost:8000/tickets/import?auto_classify=true" \
  -F "file=@tickets.csv"
```

**`curl` Example — Raw Request Body Upload (JSON):**

```bash
curl -X POST "http://localhost:8000/tickets/import?format=json&auto_classify=true" \
  -H "Content-Type: application/json" \
  -d '[
    {
      "customer_id": "CUST-2001",
      "customer_email": "bob@example.com",
      "customer_name": "Bob Lee",
      "subject": "Duplicate invoice charge",
      "description": "My card was charged twice for invoice #8841 this morning."
    }
  ]'
```

**`curl` Example — Raw Request Body Upload (XML):**

```bash
curl -X POST "http://localhost:8000/tickets/import" \
  -H "Content-Type: application/xml" \
  -d '<tickets>
    <ticket>
      <customer_id>CUST-2002</customer_id>
      <customer_email>carol@example.com</customer_email>
      <customer_name>Carol Diaz</customer_name>
      <subject>Mobile app crashes on launch</subject>
      <description>Opening the iOS app immediately crashes to the home screen after the latest update.</description>
    </ticket>
  </tickets>'
```

---

### `GET /tickets`

Lists support tickets with optional filtering, full-text search, and offset pagination. Results are ordered by `created_at DESC, id ASC`.

- **Query Parameters:**

| Name | Type | Required | Default | Constraints | Description |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `category` | [`TicketCategory`](#ticketcategory) | No | `null` | Valid enum value | Exact match on ticket category. |
| `priority` | [`TicketPriority`](#ticketpriority) | No | `null` | Valid enum value | Exact match on ticket priority. |
| `status` | [`TicketStatus`](#ticketstatus) | No | `null` | Valid enum value | Exact match on ticket status. |
| `assigned_to` | `string` | No | `null` | — | Exact match on assignee identifier/name. |
| `search` | `string` | No | `null` | — | Case-insensitive substring match (`LIKE %...%`) across `subject`, `description`, `customer_name`, `customer_email`, and `customer_id`. Blank/whitespace values are ignored. |
| `limit` | `integer` | No | `100` | `1 <= limit <= 500` | Maximum number of tickets to return. |
| `offset` | `integer` | No | `0` | `offset >= 0` | Number of matching tickets to skip. |

- **Request Body:** None
- **Status Codes:**
  - `200 OK`: Paginated ticket list returned.
  - `400 Bad Request`: Invalid filter enum or out-of-range pagination parameter (`limit` / `offset`).

**Response Example (`200 OK`):**

```json
{
  "items": [
    {
      "id": "b6d9b8b4-7a2b-4d4a-9f63-1e2f8f7c3c11",
      "customer_id": "CUST-1042",
      "customer_email": "alice.martin@example.com",
      "customer_name": "Alice Martin",
      "subject": "Cannot sign in after password reset",
      "description": "I reset my password twice today, but the login page still rejects my credentials with an authentication error.",
      "category": "account_access",
      "priority": "high",
      "status": "new",
      "created_at": "2026-12-04T08:15:00.123456Z",
      "updated_at": "2026-12-04T08:15:00.123456Z",
      "resolved_at": null,
      "assigned_to": null,
      "tags": ["login", "sso"],
      "metadata": {
        "source": "web_form",
        "browser": "Chrome 128",
        "device_type": "desktop"
      },
      "classification_confidence": 0.85,
      "classification_reasoning": "Matched account_access keywords: password, login, authentication.",
      "classification_keywords": ["password", "login", "authentication"],
      "classification_overridden": false
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

**`curl` Example:**

```bash
curl -s "http://localhost:8000/tickets?category=account_access&priority=high&status=new&search=password&limit=20&offset=0"
```

---

### `GET /tickets/{ticket_id}`

Retrieves a single support ticket by its UUID.

- **Path Parameters:**
  - `ticket_id` (`string`, required): Unique ticket identifier.
- **Query Parameters:** None
- **Request Body:** None
- **Status Codes:**
  - `200 OK`: Ticket found and returned as [`Ticket`](#ticket).
  - `404 Not Found`: No ticket exists with the given `ticket_id`.

**Response Example (`200 OK`):**

```json
{
  "id": "b6d9b8b4-7a2b-4d4a-9f63-1e2f8f7c3c11",
  "customer_id": "CUST-1042",
  "customer_email": "alice.martin@example.com",
  "customer_name": "Alice Martin",
  "subject": "Cannot sign in after password reset",
  "description": "I reset my password twice today, but the login page still rejects my credentials with an authentication error.",
  "category": "account_access",
  "priority": "high",
  "status": "new",
  "created_at": "2026-12-04T08:15:00.123456Z",
  "updated_at": "2026-12-04T08:15:00.123456Z",
  "resolved_at": null,
  "assigned_to": null,
  "tags": ["login", "sso"],
  "metadata": {
    "source": "web_form",
    "browser": "Chrome 128",
    "device_type": "desktop"
  },
  "classification_confidence": 0.85,
  "classification_reasoning": "Matched account_access keywords: password, login, authentication.",
  "classification_keywords": ["password", "login", "authentication"],
  "classification_overridden": false
}
```

**`curl` Example:**

```bash
curl -s http://localhost:8000/tickets/b6d9b8b4-7a2b-4d4a-9f63-1e2f8f7c3c11
```

---

### `PUT /tickets/{ticket_id}`

Updates one or more fields on an existing ticket. Only fields explicitly provided in the request body are modified.

- **Path Parameters:**
  - `ticket_id` (`string`, required): Unique ticket identifier.
- **Query Parameters:** None
- **Request Body Schema:** [`TicketUpdate`](#ticketupdate)
  - **Manual Override Tracking:** If `category` or `priority` is set to a value different from the ticket's current value, `classification_overridden` is automatically set to `true`.
  - **Resolution Timestamp:** Changing `status` to `"resolved"` or `"closed"` sets `resolved_at` (preserving an existing `resolved_at` if already set). Changing `status` to any other status resets `resolved_at` to `null`.
  - **Clearing `assigned_to`:** Passing `"assigned_to": null` (or an empty/whitespace string) explicitly clears the assignee. Other fields set to `null` are left unchanged.
- **Status Codes:**
  - `200 OK`: Ticket updated and returned as [`Ticket`](#ticket).
  - `400 Bad Request`: Request validation failed.
  - `404 Not Found`: No ticket exists with the given `ticket_id`.

**Request Body Example:**

```json
{
  "status": "resolved",
  "priority": "medium",
  "assigned_to": "agent-sarah",
  "tags": ["login", "sso", "resolved-by-reset"]
}
```

**Response Example (`200 OK`):**

```json
{
  "id": "b6d9b8b4-7a2b-4d4a-9f63-1e2f8f7c3c11",
  "customer_id": "CUST-1042",
  "customer_email": "alice.martin@example.com",
  "customer_name": "Alice Martin",
  "subject": "Cannot sign in after password reset",
  "description": "I reset my password twice today, but the login page still rejects my credentials with an authentication error.",
  "category": "account_access",
  "priority": "medium",
  "status": "resolved",
  "created_at": "2026-12-04T08:15:00.123456Z",
  "updated_at": "2026-12-04T08:22:10.654321Z",
  "resolved_at": "2026-12-04T08:22:10.654321Z",
  "assigned_to": "agent-sarah",
  "tags": ["login", "sso", "resolved-by-reset"],
  "metadata": {
    "source": "web_form",
    "browser": "Chrome 128",
    "device_type": "desktop"
  },
  "classification_confidence": 0.85,
  "classification_reasoning": "Matched account_access keywords: password, login, authentication.",
  "classification_keywords": ["password", "login", "authentication"],
  "classification_overridden": true
}
```

**`curl` Example:**

```bash
curl -X PUT http://localhost:8000/tickets/b6d9b8b4-7a2b-4d4a-9f63-1e2f8f7c3c11 \
  -H "Content-Type: application/json" \
  -d '{
    "status": "resolved",
    "priority": "medium",
    "assigned_to": "agent-sarah"
  }'
```

---

### `DELETE /tickets/{ticket_id}`

Deletes a support ticket and cascades deletion to its associated classification audit logs.

- **Path Parameters:**
  - `ticket_id` (`string`, required): Unique ticket identifier.
- **Query Parameters:** None
- **Request Body:** None
- **Status Codes:**
  - `204 No Content`: Ticket deleted successfully (empty response body).
  - `404 Not Found`: No ticket exists with the given `ticket_id`.

**`curl` Example:**

```bash
curl -i -X DELETE http://localhost:8000/tickets/b6d9b8b4-7a2b-4d4a-9f63-1e2f8f7c3c11
```

---

### `POST /tickets/{ticket_id}/auto-classify`

Runs the deterministic rule-based classifier on an existing ticket's `subject` and `description`.

- **Path Parameters:**
  - `ticket_id` (`string`, required): Unique ticket identifier.
- **Query Parameters:**

| Name | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `force` | `boolean` | No | `true` | When `false` and the ticket has `classification_overridden: true`, skips re-classification and returns the ticket's existing classification values without modifying the ticket. When `true`, re-classifies the ticket, resets `classification_overridden` to `false`, persists the updated ticket, and records an audit log entry. |

- **Request Body:** None
- **Status Codes:**
  - `200 OK`: Returns [`ClassificationResult`](#classificationresult).
  - `404 Not Found`: No ticket exists with the given `ticket_id`.

**Response Example (`200 OK`):**

```json
{
  "ticket_id": "b6d9b8b4-7a2b-4d4a-9f63-1e2f8f7c3c11",
  "category": "account_access",
  "priority": "high",
  "confidence": 0.85,
  "reasoning": "Matched account_access keywords: password, login, authentication.",
  "keywords_found": ["password", "login", "authentication"]
}
```

**`curl` Example:**

```bash
curl -X POST "http://localhost:8000/tickets/b6d9b8b4-7a2b-4d4a-9f63-1e2f8f7c3c11/auto-classify?force=true"
```

---

## 4. Data Models & Validation Rules

### Enumerations

#### `TicketCategory`
- `account_access`
- `technical_issue`
- `billing_question`
- `feature_request`
- `bug_report`
- `other`

#### `TicketPriority`
- `urgent`
- `high`
- `medium`
- `low`

#### `TicketStatus`
- `new`
- `in_progress`
- `waiting_customer`
- `resolved`
- `closed`

#### `TicketSource`
- `web_form`
- `email`
- `api`
- `chat`
- `phone`

#### `DeviceType`
- `desktop`
- `mobile`
- `tablet`

---

### Field Normalization & Validation Rules

| Field | Validation & Normalization Rule |
| :--- | :--- |
| `customer_id` | Leading/trailing whitespace is stripped; must not be empty or whitespace-only. |
| `customer_email` | Must be a valid email address (`EmailStr`). |
| `customer_name` | Leading/trailing whitespace is stripped; must not be empty or whitespace-only. |
| `subject` | Stripped of leading/trailing whitespace; length must be **1 to 200** characters after stripping. |
| `description` | Stripped of leading/trailing whitespace; length must be **10 to 2000** characters after stripping. |
| `assigned_to` | Optional. Stripped of leading/trailing whitespace; empty or whitespace-only strings are normalized to `null`. |
| `tags` | List of strings. Each tag is stripped, empty/whitespace-only tags are discarded, and duplicates are removed while preserving first-seen order. |
| `metadata.browser` | Stripped of leading/trailing whitespace; empty or whitespace-only values default to `"Unknown"`. |
| `classification_confidence` / `confidence` | Floating-point score constrained to `0.0 <= value <= 1.0`. |

---

### Schemas

#### `TicketMetadata`

| Field | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `source` | `TicketSource` | `"web_form"` | Submission channel. |
| `browser` | `string` | `"Unknown"` | Client browser or user-agent label. |
| `device_type` | `DeviceType` | `"desktop"` | Client device category. |

#### `TicketCreate`

| Field | Type | Required | Default | Constraints |
| :--- | :--- | :--- | :--- | :--- |
| `customer_id` | `string` | Yes | — | Non-empty after strip |
| `customer_email` | `string` | Yes | — | Valid email (`EmailStr`) |
| `customer_name` | `string` | Yes | — | Non-empty after strip |
| `subject` | `string` | Yes | — | 1–200 chars after strip |
| `description` | `string` | Yes | — | 10–2000 chars after strip |
| `category` | `TicketCategory \| null` | No | `null` | Defaults to `"other"` on create if not classified |
| `priority` | `TicketPriority \| null` | No | `null` | Defaults to `"medium"` on create if not classified |
| `status` | `TicketStatus` | No | `"new"` | Valid `TicketStatus` |
| `assigned_to` | `string \| null` | No | `null` | Empty strings normalized to `null` |
| `tags` | `string[]` | No | `[]` | Stripped and deduplicated |
| `metadata` | `TicketMetadata` | No | Default `TicketMetadata` | — |
| `auto_classify` | `boolean` | No | `false` | Triggers classification on create if `true` |

#### `TicketUpdate`

All fields are optional; omit fields you do not want to modify.

| Field | Type | Default | Constraints |
| :--- | :--- | :--- | :--- |
| `customer_id` | `string \| null` | `null` | Non-empty after strip if provided |
| `customer_email` | `string \| null` | `null` | Valid email (`EmailStr`) if provided |
| `customer_name` | `string \| null` | `null` | Non-empty after strip if provided |
| `subject` | `string \| null` | `null` | 1–200 chars after strip if provided |
| `description` | `string \| null` | `null` | 10–2000 chars after strip if provided |
| `category` | `TicketCategory \| null` | `null` | Valid `TicketCategory`; changing value marks `classification_overridden: true` |
| `priority` | `TicketPriority \| null` | `null` | Valid `TicketPriority`; changing value marks `classification_overridden: true` |
| `status` | `TicketStatus \| null` | `null` | Valid `TicketStatus`; updates `resolved_at` |
| `assigned_to` | `string \| null` | `null` | Passing `null` or `""` clears assignee |
| `tags` | `string[] \| null` | `null` | Stripped and deduplicated if provided |
| `metadata` | `TicketMetadata \| null` | `null` | Full `TicketMetadata` object if provided |

#### `Ticket`

| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | `string` | Server-generated UUIDv4 identifier. |
| `customer_id` | `string` | Customer identifier. |
| `customer_email` | `string` | Validated customer email address. |
| `customer_name` | `string` | Customer display name. |
| `subject` | `string` | Ticket subject (1–200 chars). |
| `description` | `string` | Ticket description (10–2000 chars). |
| `category` | `TicketCategory` | Assigned ticket category. |
| `priority` | `TicketPriority` | Assigned ticket priority. |
| `status` | `TicketStatus` | Current workflow status. |
| `created_at` | `datetime` | UTC ISO-8601 creation timestamp. |
| `updated_at` | `datetime` | UTC ISO-8601 last-update timestamp. |
| `resolved_at` | `datetime \| null` | UTC ISO-8601 resolution timestamp (`null` unless status is `resolved` or `closed`). |
| `assigned_to` | `string \| null` | Assigned agent identifier, or `null`. |
| `tags` | `string[]` | Normalized list of tags. |
| `metadata` | `TicketMetadata` | Channel and client metadata. |
| `classification_confidence` | `float \| null` | Confidence score in `[0.0, 1.0]`, or `null` if never auto-classified. |
| `classification_reasoning` | `string \| null` | Human-readable explanation from classifier, or `null`. |
| `classification_keywords` | `string[]` | Keywords matched during classification. |
| `classification_overridden` | `boolean` | `true` if `category` or `priority` was manually changed via `PUT /tickets/{ticket_id}`. |

#### `ClassificationResult`

| Field | Type | Description |
| :--- | :--- | :--- |
| `ticket_id` | `string` | Ticket UUID. |
| `category` | `TicketCategory` | Classified (or preserved) category. |
| `priority` | `TicketPriority` | Classified (or preserved) priority. |
| `confidence` | `float` | Score in `[0.0, 1.0]` (`0.35` fallback if skipped via `force=false` on a ticket with no prior confidence). |
| `reasoning` | `string` | Explanation of matched rules or override skip notice. |
| `keywords_found` | `string[]` | Matched keywords. |

#### `ImportErrorDetail`

| Field | Type | Description |
| :--- | :--- | :--- |
| `row` | `integer` | 1-based record/line number where validation failed (for CSV, header is line `1` and first data row is `2`; for JSON and XML, first record is `1`). |
| `field` | `string` | Dot-joined field path (or `"record"` for non-object JSON entries). |
| `message` | `string` | Validation failure description. |

#### `ImportSummary`

| Field | Type | Description |
| :--- | :--- | :--- |
| `total` | `integer` | Total parsed ticket records in the payload. |
| `successful` | `integer` | Count of records created successfully. |
| `failed` | `integer` | Count of records that failed validation. |
| `imported_ids` | `string[]` | UUIDs of newly created tickets. |
| `errors` | `ImportErrorDetail[]` | Per-field validation error details across all failed records. |

---

## 5. Bulk Import Formats (`POST /tickets/import`)

### Format Detection

If `?format=` (`csv`, `json`, or `xml`) is supplied, it is used directly. Otherwise, the server inspects:
1. Uploaded filename extension: `.csv`, `.json`, `.xml`
2. MIME type (`Content-Type` without parameters):
   - CSV: `text/csv`, `application/csv`, `application/vnd.ms-excel`
   - JSON: `application/json`, `text/json`
   - XML: `application/xml`, `text/xml`

---

### CSV Format

- **Encoding:** UTF-8, with optional UTF-8 BOM (`utf-8-sig`) automatically stripped.
- **Headers:** Header names are trimmed of surrounding whitespace.
  - **Required columns:** `customer_id`, `customer_email`, `customer_name`, `subject`, `description`
  - **Optional columns:** `category`, `priority`, `status`, `assigned_to`, `tags`
  - **Flat metadata columns:** `source`, `browser`, `device_type` (combined into `metadata` when non-empty)
- **Tags:** The `tags` column accepts `;` or `,` delimiters (e.g., `login;sso` or `login, sso`), trimmed and deduplicated.
- **Blank Rows:** Completely empty rows are ignored.

**Example CSV:**

```csv
customer_id,customer_email,customer_name,subject,description,category,priority,status,assigned_to,tags,source,browser,device_type
CUST-101,alice@example.com,Alice Smith,Login fails with 2FA,Two-factor code is rejected every time I sign into the portal.,account_access,high,new,agent-1,"login;2fa",web_form,Chrome 128,desktop
CUST-102,bob@example.com,Bob Jones,Billing discrepancy on March invoice,Charged twice for the pro plan subscription on March 1.,billing_question,medium,new,,billing,email,Safari 17,mobile
```

---

### JSON Format

- **Encoding:** UTF-8 (optional BOM handled).
- **Accepted Structures:**
  1. Top-level JSON array of [`TicketCreate`](#ticketcreate) objects: `[ { ... }, { ... } ]`
  2. Top-level JSON object containing a `"tickets"` array: `{ "tickets": [ { ... }, { ... } ] }`

**Example JSON (Wrapped Object):**

```json
{
  "tickets": [
    {
      "customer_id": "CUST-201",
      "customer_email": "eva@example.com",
      "customer_name": "Eva Novak",
      "subject": "Export button freezes on large tables",
      "description": "Clicking Export CSV with more than 5,000 rows causes the browser tab to freeze indefinitely.",
      "tags": ["export", "performance"],
      "metadata": {
        "source": "web_form",
        "browser": "Firefox 130",
        "device_type": "desktop"
      }
    }
  ]
}
```

---

### XML Format

- **Security:** Parsed with `defusedxml.ElementTree`, blocking XML External Entity (XXE), DTD entity expansion, and related XML attacks (rejected with `400 Bad Request`).
- **Root & Record Elements:** Either `<tickets><ticket>...</ticket></tickets>` or a single `<ticket>...</ticket>` root element.
- **Required Child Elements:** `<customer_id>`, `<customer_email>`, `<customer_name>`, `<subject>`, `<description>`
- **Optional Child Elements:** `<category>`, `<priority>`, `<status>`, `<assigned_to>`
- **Tags:** Either nested `<tags><tag>...</tag></tags>` elements or delimited text `<tags>tag1,tag2;tag3</tags>`.
- **Metadata:** Optional `<metadata>` block with `<source>`, `<browser>`, and `<device_type>`.

**Example XML:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<tickets>
  <ticket>
    <customer_id>CUST-301</customer_id>
    <customer_email>liam@example.com</customer_email>
    <customer_name>Liam Chen</customer_name>
    <subject>Add dark mode to dashboard</subject>
    <description>It would be great to have a dark theme toggle in user preferences for night shifts.</description>
    <tags>
      <tag>ui</tag>
      <tag>dark-mode</tag>
    </tags>
    <metadata>
      <source>web_form</source>
      <browser>Edge 128</browser>
      <device_type>desktop</device_type>
    </metadata>
  </ticket>
</tickets>
```

---

### Partial Failure Reporting

`POST /tickets/import` treats record-level validation independently from file-level parsing:
- Valid rows are saved and their generated UUIDs appear in `imported_ids` (`successful` count).
- Invalid rows are skipped without rolling back valid rows (`failed` count increments once per failed row, while `errors` contains one `ImportErrorDetail` object per failing field on that row).

---

## 6. Error Response Formats

### HTTP `400 Bad Request` — Request Validation Error

Returned when request JSON body, path, or query parameters fail Pydantic/FastAPI validation (handled globally for `RequestValidationError`).

```json
{
  "error": "Validation Error",
  "detail": "Request validation failed",
  "details": [
    {
      "type": "value_error",
      "loc": ["body", "description"],
      "msg": "Value error, description must be at least 10 non-whitespace character(s)",
      "input": "Too short"
    }
  ]
}
```

### HTTP `400 Bad Request` — Import Parse Error

Returned by `POST /tickets/import` when the file or payload cannot be parsed at the structural level (empty file, unsupported extension/MIME type, missing required CSV columns, malformed JSON/XML, unsafe XML, or no ticket records found).

```json
{
  "detail": "Missing required CSV column(s): customer_email, description"
}
```

### HTTP `404 Not Found` — Resource Not Found

Returned by `GET /tickets/{ticket_id}`, `PUT /tickets/{ticket_id}`, `DELETE /tickets/{ticket_id}`, and `POST /tickets/{ticket_id}/auto-classify` when the specified `ticket_id` does not exist.

```json
{
  "detail": "Ticket 'b6d9b8b4-7a2b-4d4a-9f63-1e2f8f7c3c11' not found"
}
```
