"""SQLite repository for support ticket CRUD, filtering, and classification audit logs."""

from datetime import datetime, timezone
import json
import sqlite3
from typing import Any

from src.database import Database
from src.models.ticket import (
    ClassificationResult,
    Ticket,
    TicketCategory,
    TicketMetadata,
    TicketPriority,
    TicketStatus,
)


def _enum_value(value: TicketCategory | TicketPriority | TicketStatus | str) -> str:
    return value.value if hasattr(value, "value") else str(value)


def _row_to_ticket(row: sqlite3.Row) -> Ticket:
    return Ticket(
        id=row["id"],
        customer_id=row["customer_id"],
        customer_email=row["customer_email"],
        customer_name=row["customer_name"],
        subject=row["subject"],
        description=row["description"],
        category=TicketCategory(row["category"]),
        priority=TicketPriority(row["priority"]),
        status=TicketStatus(row["status"]),
        created_at=datetime.fromisoformat(row["created_at"]),
        updated_at=datetime.fromisoformat(row["updated_at"]),
        resolved_at=(
            datetime.fromisoformat(row["resolved_at"]) if row["resolved_at"] else None
        ),
        assigned_to=row["assigned_to"],
        tags=json.loads(row["tags_json"]),
        metadata=TicketMetadata.model_validate(json.loads(row["metadata_json"])),
        classification_confidence=row["classification_confidence"],
        classification_reasoning=row["classification_reasoning"],
        classification_keywords=json.loads(row["classification_keywords_json"]),
        classification_overridden=bool(row["classification_overridden"]),
    )


class TicketRepository:
    """Data-access layer for tickets and classification_logs tables."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def create(self, ticket: Ticket) -> Ticket:
        """Insert a new ticket record and return it."""
        with self._db.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO tickets (
                    id, customer_id, customer_email, customer_name,
                    subject, description, category, priority, status,
                    created_at, updated_at, resolved_at, assigned_to,
                    tags_json, metadata_json,
                    classification_confidence, classification_reasoning,
                    classification_keywords_json, classification_overridden
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ticket.id,
                    ticket.customer_id,
                    str(ticket.customer_email),
                    ticket.customer_name,
                    ticket.subject,
                    ticket.description,
                    ticket.category.value,
                    ticket.priority.value,
                    ticket.status.value,
                    ticket.created_at.isoformat(),
                    ticket.updated_at.isoformat(),
                    ticket.resolved_at.isoformat() if ticket.resolved_at else None,
                    ticket.assigned_to,
                    json.dumps(ticket.tags),
                    ticket.metadata.model_dump_json(),
                    ticket.classification_confidence,
                    ticket.classification_reasoning,
                    json.dumps(ticket.classification_keywords),
                    int(ticket.classification_overridden),
                ),
            )
        return ticket

    def get_by_id(self, ticket_id: str) -> Ticket | None:
        """Fetch a single ticket by ID, or None if not found."""
        with self._db.get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM tickets WHERE id = ?",
                (ticket_id,),
            ).fetchone()
        return _row_to_ticket(row) if row is not None else None

    def list_tickets(
        self,
        category: TicketCategory | str | None = None,
        priority: TicketPriority | str | None = None,
        status: TicketStatus | str | None = None,
        assigned_to: str | None = None,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[Ticket], int]:
        """Return filtered, paginated tickets alongside the total matching count."""
        conditions: list[str] = []
        params: list[Any] = []

        if category is not None:
            conditions.append("category = ?")
            params.append(_enum_value(category))
        if priority is not None:
            conditions.append("priority = ?")
            params.append(_enum_value(priority))
        if status is not None:
            conditions.append("status = ?")
            params.append(_enum_value(status))
        if assigned_to is not None:
            conditions.append("assigned_to = ?")
            params.append(assigned_to)
        if search is not None and search.strip():
            pattern = f"%{search.strip()}%"
            conditions.append(
                "(subject LIKE ? COLLATE NOCASE "
                "OR description LIKE ? COLLATE NOCASE "
                "OR customer_name LIKE ? COLLATE NOCASE "
                "OR customer_email LIKE ? COLLATE NOCASE "
                "OR customer_id LIKE ? COLLATE NOCASE)"
            )
            params.extend([pattern, pattern, pattern, pattern, pattern])

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        with self._db.get_connection() as conn:
            total = conn.execute(
                f"SELECT COUNT(*) AS cnt FROM tickets {where_clause}",
                params,
            ).fetchone()["cnt"]

            rows = conn.execute(
                f"""
                SELECT * FROM tickets
                {where_clause}
                ORDER BY created_at DESC, id ASC
                LIMIT ? OFFSET ?
                """,
                [*params, limit, offset],
            ).fetchall()

        return [_row_to_ticket(row) for row in rows], int(total)

    def update(self, ticket: Ticket) -> Ticket:
        """Persist changes to an existing ticket and return it."""
        with self._db.get_connection() as conn:
            conn.execute(
                """
                UPDATE tickets SET
                    customer_id = ?,
                    customer_email = ?,
                    customer_name = ?,
                    subject = ?,
                    description = ?,
                    category = ?,
                    priority = ?,
                    status = ?,
                    updated_at = ?,
                    resolved_at = ?,
                    assigned_to = ?,
                    tags_json = ?,
                    metadata_json = ?,
                    classification_confidence = ?,
                    classification_reasoning = ?,
                    classification_keywords_json = ?,
                    classification_overridden = ?
                WHERE id = ?
                """,
                (
                    ticket.customer_id,
                    str(ticket.customer_email),
                    ticket.customer_name,
                    ticket.subject,
                    ticket.description,
                    ticket.category.value,
                    ticket.priority.value,
                    ticket.status.value,
                    ticket.updated_at.isoformat(),
                    ticket.resolved_at.isoformat() if ticket.resolved_at else None,
                    ticket.assigned_to,
                    json.dumps(ticket.tags),
                    ticket.metadata.model_dump_json(),
                    ticket.classification_confidence,
                    ticket.classification_reasoning,
                    json.dumps(ticket.classification_keywords),
                    int(ticket.classification_overridden),
                    ticket.id,
                ),
            )
        return ticket

    def delete(self, ticket_id: str) -> bool:
        """Delete a ticket by ID (cascading to classification_logs). Returns True if deleted."""
        with self._db.get_connection() as conn:
            cursor = conn.execute(
                "DELETE FROM tickets WHERE id = ?",
                (ticket_id,),
            )
            return cursor.rowcount > 0

    def log_classification(
        self,
        ticket_id: str,
        result: ClassificationResult,
        triggered_by: str,
    ) -> None:
        """Record an immutable classification decision in classification_logs."""
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._db.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO classification_logs (
                    ticket_id, category, priority, confidence,
                    reasoning, keywords_json, triggered_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ticket_id,
                    result.category.value,
                    result.priority.value,
                    result.confidence,
                    result.reasoning,
                    json.dumps(result.keywords_found),
                    triggered_by,
                    now_iso,
                ),
            )

    def get_classification_logs(self, ticket_id: str) -> list[dict[str, Any]]:
        """Return classification log entries for a ticket ordered oldest-to-newest."""
        with self._db.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT id, ticket_id, category, priority, confidence,
                       reasoning, keywords_json, triggered_by, created_at
                FROM classification_logs
                WHERE ticket_id = ?
                ORDER BY id ASC
                """,
                (ticket_id,),
            ).fetchall()

        return [
            {
                "id": row["id"],
                "ticket_id": row["ticket_id"],
                "category": row["category"],
                "priority": row["priority"],
                "confidence": row["confidence"],
                "reasoning": row["reasoning"],
                "keywords": json.loads(row["keywords_json"]),
                "triggered_by": row["triggered_by"],
                "created_at": row["created_at"],
            }
            for row in rows
        ]
