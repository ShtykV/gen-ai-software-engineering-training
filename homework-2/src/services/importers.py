"""Multi-format bulk ticket importers for CSV, JSON, and XML payloads."""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
import io
import json
from pathlib import Path
import re
from typing import Any
import xml.etree.ElementTree as ET

from defusedxml import DefusedXmlException
from defusedxml import ElementTree as DefusedET
from pydantic import ValidationError

from src.models.ticket import ImportErrorDetail, TicketCreate

_REQUIRED_CSV_HEADERS = {
    "customer_id",
    "customer_email",
    "customer_name",
    "subject",
    "description",
}
_TAG_SPLIT_RE = re.compile(r"[;,]+")


class ImportParseError(ValueError):
    """Raised when an import file cannot be parsed or is structurally invalid."""


@dataclass
class ParsedRow:
    """Result of parsing and validating a single record from an import file."""

    row_number: int
    ticket: TicketCreate | None = None
    errors: list[ImportErrorDetail] = field(default_factory=list)


def _parse_tags_string(raw: str | None) -> list[str]:
    if not raw or not raw.strip():
        return []
    return [part.strip() for part in _TAG_SPLIT_RE.split(raw) if part.strip()]


def _validate_record(row_number: int, payload: dict[str, Any]) -> ParsedRow:
    try:
        ticket = TicketCreate.model_validate(payload)
        return ParsedRow(row_number=row_number, ticket=ticket, errors=[])
    except ValidationError as exc:
        errors = [
            ImportErrorDetail(
                row=row_number,
                field=".".join(str(loc) for loc in err.get("loc", ())) or "record",
                message=err.get("msg", "Validation error"),
            )
            for err in exc.errors()
        ]
        return ParsedRow(row_number=row_number, ticket=None, errors=errors)


def parse_csv(content: bytes) -> list[ParsedRow]:
    """Parse UTF-8 (with optional BOM) CSV ticket records."""
    if not content or not content.strip():
        raise ImportParseError("CSV file is empty")

    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ImportParseError(f"CSV file must be UTF-8 encoded: {exc}") from exc

    reader = csv.DictReader(io.StringIO(text, newline=""))
    if not reader.fieldnames:
        raise ImportParseError("CSV file is missing a header row")

    normalized_headers = [h.strip() if h else "" for h in reader.fieldnames]
    reader.fieldnames = normalized_headers

    missing = _REQUIRED_CSV_HEADERS - set(normalized_headers)
    if missing:
        raise ImportParseError(
            f"Missing required CSV column(s): {', '.join(sorted(missing))}"
        )

    results: list[ParsedRow] = []
    for raw_row in reader:
        row_number = reader.line_num
        values = [v.strip() for k, v in raw_row.items() if k is not None and isinstance(v, str)]
        if not any(values):
            continue

        payload: dict[str, Any] = {
            "customer_id": (raw_row.get("customer_id") or "").strip(),
            "customer_email": (raw_row.get("customer_email") or "").strip(),
            "customer_name": (raw_row.get("customer_name") or "").strip(),
            "subject": (raw_row.get("subject") or "").strip(),
            "description": (raw_row.get("description") or "").strip(),
        }

        for optional_key in ("category", "priority", "status", "assigned_to"):
            val = (raw_row.get(optional_key) or "").strip()
            if val:
                payload[optional_key] = val

        raw_tags = raw_row.get("tags")
        if raw_tags and raw_tags.strip():
            payload["tags"] = _parse_tags_string(raw_tags)

        metadata: dict[str, str] = {}
        for meta_key in ("source", "browser", "device_type"):
            val = (raw_row.get(meta_key) or "").strip()
            if val:
                metadata[meta_key] = val
        if metadata:
            payload["metadata"] = metadata

        results.append(_validate_record(row_number, payload))

    if not results:
        raise ImportParseError("CSV file contains no ticket rows")

    return results


def parse_json(content: bytes) -> list[ParsedRow]:
    """Parse JSON array or {'tickets': [...]} ticket records."""
    if not content or not content.strip():
        raise ImportParseError("Invalid JSON payload: empty content")

    try:
        text = content.decode("utf-8-sig")
        data = json.loads(text)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ImportParseError(f"Invalid JSON payload: {exc}") from exc

    if isinstance(data, dict) and isinstance(data.get("tickets"), list):
        items = data["tickets"]
    elif isinstance(data, list):
        items = data
    else:
        raise ImportParseError(
            "JSON payload must be a JSON array of tickets or an object with a 'tickets' array"
        )

    if not items:
        raise ImportParseError("JSON payload contains no ticket records")

    results: list[ParsedRow] = []
    for row_number, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            results.append(
                ParsedRow(
                    row_number=row_number,
                    ticket=None,
                    errors=[
                        ImportErrorDetail(
                            row=row_number,
                            field="record",
                            message="Each ticket entry must be a JSON object",
                        )
                    ],
                )
            )
            continue
        results.append(_validate_record(row_number, item))

    return results


def parse_xml(content: bytes) -> list[ParsedRow]:
    """Parse XML ticket records safely using defusedxml to block XXE attacks."""
    if not content or not content.strip():
        raise ImportParseError("Invalid XML payload: empty content")

    try:
        root = DefusedET.fromstring(content)
    except DefusedXmlException as exc:
        raise ImportParseError(f"Unsafe or invalid XML payload: {exc}") from exc
    except ET.ParseError as exc:
        raise ImportParseError(f"Invalid XML syntax: {exc}") from exc

    ticket_elements = [root] if root.tag == "ticket" else root.findall("ticket")
    if not ticket_elements:
        raise ImportParseError("No <ticket> elements found in XML payload")

    results: list[ParsedRow] = []
    for row_number, elem in enumerate(ticket_elements, start=1):
        payload: dict[str, Any] = {
            "customer_id": (elem.findtext("customer_id") or "").strip(),
            "customer_email": (elem.findtext("customer_email") or "").strip(),
            "customer_name": (elem.findtext("customer_name") or "").strip(),
            "subject": (elem.findtext("subject") or "").strip(),
            "description": (elem.findtext("description") or "").strip(),
        }

        for optional_key in ("category", "priority", "status", "assigned_to"):
            val = (elem.findtext(optional_key) or "").strip()
            if val:
                payload[optional_key] = val

        tags_el = elem.find("tags")
        if tags_el is not None:
            tag_children = [
                (child.text or "").strip()
                for child in tags_el.findall("tag")
                if (child.text or "").strip()
            ]
            if tag_children:
                payload["tags"] = tag_children
            elif tags_el.text and tags_el.text.strip():
                payload["tags"] = _parse_tags_string(tags_el.text)

        meta_el = elem.find("metadata")
        if meta_el is not None:
            metadata: dict[str, str] = {}
            for meta_key in ("source", "browser", "device_type"):
                val = (meta_el.findtext(meta_key) or "").strip()
                if val:
                    metadata[meta_key] = val
            if metadata:
                payload["metadata"] = metadata

        results.append(_validate_record(row_number, payload))

    return results


def detect_format(filename: str | None, content_type: str | None) -> str:
    """Detect import format ('csv', 'json', or 'xml') from filename or MIME type."""
    if filename:
        suffix = Path(filename).suffix.lower()
        if suffix == ".csv":
            return "csv"
        if suffix == ".json":
            return "json"
        if suffix == ".xml":
            return "xml"

    if content_type:
        mime = content_type.split(";", 1)[0].strip().lower()
        if mime in {"text/csv", "application/csv", "application/vnd.ms-excel"}:
            return "csv"
        if mime in {"application/json", "text/json"}:
            return "json"
        if mime in {"application/xml", "text/xml"}:
            return "xml"

    raise ImportParseError("Unsupported import file format. Expected CSV, JSON, or XML.")


def parse_tickets(content: bytes, fmt: str) -> list[ParsedRow]:
    """Dispatch parsing to the appropriate format-specific parser."""
    normalized = fmt.strip().lower()
    if normalized == "csv":
        return parse_csv(content)
    if normalized == "json":
        return parse_json(content)
    if normalized == "xml":
        return parse_xml(content)
    raise ImportParseError(f"Unsupported import format: {fmt}")
