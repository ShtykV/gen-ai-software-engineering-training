"""Unit tests for XML ticket importer including XXE protection."""

from pathlib import Path

import pytest

from src.models.ticket import DeviceType, TicketSource
from src.services.importers import ImportParseError, parse_tickets, parse_xml

BASE_DIR = Path(__file__).resolve().parent.parent
DEMO_DIR = BASE_DIR / "demo"


def test_parse_valid_sample_xml_30_tickets() -> None:
    content = (DEMO_DIR / "sample_tickets.xml").read_bytes()
    rows = parse_tickets(content, "xml")

    assert len(rows) == 30
    assert all(row.ticket is not None and not row.errors for row in rows)
    assert rows[0].row_number == 1
    assert rows[-1].row_number == 30
    assert rows[0].ticket is not None
    assert len(rows[0].ticket.tags) > 0


def test_parse_xml_malformed_raises() -> None:
    with pytest.raises(ImportParseError, match="Invalid XML"):
        parse_xml(b"<tickets><ticket><subject>Unclosed</tickets>")

    with pytest.raises(ImportParseError):
        parse_xml(b"")


def test_parse_xml_missing_ticket_children_raises() -> None:
    with pytest.raises(ImportParseError, match="No <ticket>"):
        parse_xml(b"<?xml version='1.0'?><tickets></tickets>")

    with pytest.raises(ImportParseError, match="No <ticket>"):
        parse_xml(b"<?xml version='1.0'?><items><item><subject>x</subject></item></items>")


def test_parse_xml_partial_invalid_elements_reported() -> None:
    content = (DEMO_DIR / "invalid_tickets.xml").read_bytes()
    rows = parse_xml(content)

    assert len(rows) == 3
    assert rows[0].row_number == 1
    assert rows[0].ticket is not None
    assert rows[0].errors == []

    assert rows[1].row_number == 2
    assert rows[1].ticket is None
    assert any(err.field == "customer_email" and err.row == 2 for err in rows[1].errors)

    assert rows[2].row_number == 3
    assert rows[2].ticket is None
    assert any(err.field == "priority" and err.row == 3 for err in rows[2].errors)


def test_parse_xml_xxe_payload_rejected_safely() -> None:
    xxe_payload = b"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE foo [
  <!ENTITY xxe SYSTEM "file:///etc/passwd">
]>
<tickets>
  <ticket>
    <customer_id>CUST-XXE</customer_id>
    <customer_email>sec@example.com</customer_email>
    <customer_name>Security Test</customer_name>
    <subject>&xxe;</subject>
    <description>Attempting external entity expansion in XML payload.</description>
  </ticket>
</tickets>
"""
    with pytest.raises(ImportParseError, match="Unsafe or invalid XML"):
        parse_xml(xxe_payload)


def test_parse_xml_minimal_fields_and_inline_tags() -> None:
    minimal_xml = b"""<?xml version="1.0" encoding="utf-8"?>
<tickets>
  <ticket>
    <customer_id>CUST-301</customer_id>
    <customer_email>minimal@example.com</customer_email>
    <customer_name>Minimal User</customer_name>
    <subject>Minimal XML ticket</subject>
    <description>This XML ticket omits optional metadata and uses inline tags.</description>
    <tags>xml; minimal</tags>
  </ticket>
</tickets>
"""
    rows = parse_xml(minimal_xml)
    assert len(rows) == 1
    ticket = rows[0].ticket
    assert ticket is not None
    assert ticket.tags == ["xml", "minimal"]
    assert ticket.metadata.source == TicketSource.WEB_FORM
    assert ticket.metadata.device_type == DeviceType.DESKTOP
