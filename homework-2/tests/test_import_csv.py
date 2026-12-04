"""Unit tests for CSV ticket importer and format detection."""

from pathlib import Path

import pytest

from src.models.ticket import DeviceType, TicketCategory, TicketPriority, TicketSource
from src.services.importers import (
    ImportParseError,
    detect_format,
    parse_csv,
    parse_tickets,
)

BASE_DIR = Path(__file__).resolve().parent.parent
DEMO_DIR = BASE_DIR / "demo"


def test_parse_valid_sample_csv_50_tickets() -> None:
    content = (DEMO_DIR / "sample_tickets.csv").read_bytes()
    rows = parse_csv(content)

    assert len(rows) == 50
    assert all(row.ticket is not None and not row.errors for row in rows)

    categories = {row.ticket.category for row in rows if row.ticket}
    priorities = {row.ticket.priority for row in rows if row.ticket}
    assert len(categories) == 6
    assert len(priorities) == 4


def test_parse_csv_with_utf8_bom_and_blank_lines() -> None:
    raw = (
        "\ufeffcustomer_id,customer_email,customer_name,subject,description\n"
        "\n"
        "CUST-1,alice@example.com,Alice,Login issue,Cannot log into the portal since morning.\n"
        "   ,   ,   ,   ,   \n"
        "CUST-2,bob@example.com,Bob,Billing invoice,Need a copy of last month billing invoice.\n"
        "\n"
    ).encode("utf-8")

    rows = parse_csv(raw)
    assert len(rows) == 2
    assert rows[0].ticket is not None
    assert rows[0].ticket.customer_id == "CUST-1"
    assert rows[0].row_number == 3
    assert rows[1].ticket is not None
    assert rows[1].ticket.customer_id == "CUST-2"
    assert rows[1].row_number == 5


def test_parse_csv_partial_valid_and_invalid_rows_reports_exact_row_numbers() -> None:
    content = (DEMO_DIR / "invalid_tickets.csv").read_bytes()
    rows = parse_csv(content)

    assert len(rows) == 4
    # Row 2 (first data row after header) is valid
    assert rows[0].row_number == 2
    assert rows[0].ticket is not None
    assert rows[0].errors == []

    # Row 3 has invalid email
    assert rows[1].row_number == 3
    assert rows[1].ticket is None
    assert any(err.field == "customer_email" and err.row == 3 for err in rows[1].errors)

    # Row 4 has too-short description
    assert rows[2].row_number == 4
    assert rows[2].ticket is None
    assert any(err.field == "description" and err.row == 4 for err in rows[2].errors)

    # Row 5 has invalid category enum
    assert rows[3].row_number == 5
    assert rows[3].ticket is None
    assert any(err.field == "category" and err.row == 5 for err in rows[3].errors)


def test_parse_csv_missing_required_headers_raises() -> None:
    raw = b"customer_id,customer_email,subject\nCUST-1,a@example.com,Missing fields\n"
    with pytest.raises(ImportParseError, match="Missing required CSV column"):
        parse_csv(raw)


def test_parse_csv_empty_content_raises() -> None:
    with pytest.raises(ImportParseError):
        parse_csv(b"")

    header_only = b"customer_id,customer_email,customer_name,subject,description\n\n"
    with pytest.raises(ImportParseError, match="no ticket rows"):
        parse_csv(header_only)


def test_parse_csv_tags_and_metadata_flattening() -> None:
    raw = (
        "customer_id,customer_email,customer_name,subject,description,"
        "category,priority,tags,source,browser,device_type\n"
        "CUST-10,dev@example.com,Dev User,API timeout,Requests to v2 endpoint time out consistently.,"
        "technical_issue,high,\"api; timeout; api\",api,Chrome 131,mobile\n"
        "CUST-11,ops@example.com,Ops User,Billing help,Invoice total does not match our subscription.,"
        "billing_question,medium,\"billing, invoice\",email,Firefox 133,tablet\n"
    ).encode("utf-8")

    rows = parse_csv(raw)
    assert len(rows) == 2

    t1 = rows[0].ticket
    assert t1 is not None
    assert t1.category == TicketCategory.TECHNICAL_ISSUE
    assert t1.priority == TicketPriority.HIGH
    assert t1.tags == ["api", "timeout"]
    assert t1.metadata.source == TicketSource.API
    assert t1.metadata.browser == "Chrome 131"
    assert t1.metadata.device_type == DeviceType.MOBILE

    t2 = rows[1].ticket
    assert t2 is not None
    assert t2.tags == ["billing", "invoice"]
    assert t2.metadata.source == TicketSource.EMAIL
    assert t2.metadata.device_type == DeviceType.TABLET


def test_detect_format_and_parse_tickets_dispatch() -> None:
    assert detect_format("tickets.csv", None) == "csv"
    assert detect_format("tickets.JSON", None) == "json"
    assert detect_format("tickets.xml", None) == "xml"
    assert detect_format(None, "text/csv; charset=utf-8") == "csv"
    assert detect_format(None, "application/json") == "json"
    assert detect_format(None, "application/xml") == "xml"

    with pytest.raises(ImportParseError, match="Unsupported"):
        detect_format("tickets.yaml", "application/x-yaml")

    with pytest.raises(ImportParseError, match="Unsupported"):
        parse_tickets(b"{}", "yaml")
