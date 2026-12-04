"""Unit tests for JSON ticket importer."""

import json
from pathlib import Path

import pytest

from src.models.ticket import TicketCategory, TicketPriority
from src.services.importers import ImportParseError, parse_json, parse_tickets

BASE_DIR = Path(__file__).resolve().parent.parent
DEMO_DIR = BASE_DIR / "demo"
FIXTURES_DIR = BASE_DIR / "tests" / "fixtures"


def test_parse_valid_sample_json_20_tickets() -> None:
    content = (DEMO_DIR / "sample_tickets.json").read_bytes()
    rows = parse_tickets(content, "json")

    assert len(rows) == 20
    assert all(row.ticket is not None and not row.errors for row in rows)
    assert rows[0].row_number == 1
    assert rows[-1].row_number == 20


def test_parse_json_wrapped_tickets_object() -> None:
    raw_items = json.loads((FIXTURES_DIR / "valid_small.json").read_text(encoding="utf-8"))
    wrapped = json.dumps({"tickets": raw_items}).encode("utf-8")

    rows = parse_json(wrapped)
    assert len(rows) == 3
    assert all(row.ticket is not None for row in rows)
    assert rows[0].ticket is not None
    assert isinstance(rows[0].ticket.category, TicketCategory)
    assert isinstance(rows[0].ticket.priority, TicketPriority)


def test_parse_json_malformed_syntax_raises() -> None:
    with pytest.raises(ImportParseError, match="Invalid JSON"):
        parse_json(b'[{"customer_id": "CUST-1", broken json}]')

    with pytest.raises(ImportParseError):
        parse_json(b"   ")


def test_parse_json_partial_invalid_records_reported() -> None:
    content = (DEMO_DIR / "invalid_tickets.json").read_bytes()
    rows = parse_json(content)

    assert len(rows) == 3
    assert rows[0].row_number == 1
    assert rows[0].ticket is not None
    assert rows[0].errors == []

    assert rows[1].row_number == 2
    assert rows[1].ticket is None
    assert any(err.field == "customer_email" and err.row == 2 for err in rows[1].errors)

    assert rows[2].row_number == 3
    assert rows[2].ticket is None
    assert any(err.field == "subject" and err.row == 3 for err in rows[2].errors)


def test_parse_json_empty_array_and_invalid_root_raises() -> None:
    with pytest.raises(ImportParseError, match="no ticket"):
        parse_json(b"[]")

    with pytest.raises(ImportParseError, match="no ticket"):
        parse_json(b'{"tickets": []}')

    with pytest.raises(ImportParseError, match="JSON array"):
        parse_json(b'{"unexpected": 123}')


def test_parse_json_non_object_item_reported_as_row_error() -> None:
    payload = json.dumps(
        [
            "not-an-object",
            {
                "customer_id": "CUST-55",
                "customer_email": "ok@example.com",
                "customer_name": "Valid Name",
                "subject": "Valid object after invalid item",
                "description": "This second JSON entry is a valid ticket object.",
            },
        ]
    ).encode("utf-8")

    rows = parse_json(payload)
    assert len(rows) == 2
    assert rows[0].ticket is None
    assert rows[0].errors[0].row == 1
    assert rows[1].ticket is not None
    assert rows[1].ticket.customer_id == "CUST-55"
