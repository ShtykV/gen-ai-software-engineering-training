"""Business logic layer connecting ticket repository, classifier, and importers."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import uuid

from src.models.ticket import (
    ClassificationResult,
    ImportErrorDetail,
    ImportSummary,
    Ticket,
    TicketCategory,
    TicketCreate,
    TicketPriority,
    TicketStatus,
    TicketUpdate,
)
from src.repositories.ticket_repository import TicketRepository
from src.services.classifier import TicketClassifier
from src.services.importers import detect_format, parse_tickets

_RESOLVED_STATUSES = {TicketStatus.RESOLVED, TicketStatus.CLOSED}


class TicketService:
    """Orchestrates ticket CRUD, auto-classification, manual overrides, and bulk import."""

    def __init__(self, repo: TicketRepository, classifier: TicketClassifier) -> None:
        self._repo = repo
        self._classifier = classifier

    def create_ticket(
        self,
        data: TicketCreate,
        auto_classify: bool = False,
        triggered_by: str = "auto_on_create",
    ) -> Ticket:
        """Create and persist a ticket, optionally running rule-based auto-classification."""
        ticket_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        should_classify = auto_classify or data.auto_classify

        classification_result: ClassificationResult | None = None
        if should_classify:
            classification_result = self._classifier.classify(
                subject=data.subject,
                description=data.description,
                ticket_id=ticket_id,
            )
            category = classification_result.category
            priority = classification_result.priority
            confidence: float | None = classification_result.confidence
            reasoning: str | None = classification_result.reasoning
            keywords = classification_result.keywords_found
        else:
            category = data.category or TicketCategory.OTHER
            priority = data.priority or TicketPriority.MEDIUM
            confidence = None
            reasoning = None
            keywords = []

        resolved_at = now if data.status in _RESOLVED_STATUSES else None

        ticket = Ticket(
            id=ticket_id,
            customer_id=data.customer_id,
            customer_email=data.customer_email,
            customer_name=data.customer_name,
            subject=data.subject,
            description=data.description,
            category=category,
            priority=priority,
            status=data.status,
            created_at=now,
            updated_at=now,
            resolved_at=resolved_at,
            assigned_to=data.assigned_to,
            tags=data.tags,
            metadata=data.metadata,
            classification_confidence=confidence,
            classification_reasoning=reasoning,
            classification_keywords=keywords,
            classification_overridden=False,
        )

        created = self._repo.create(ticket)
        if classification_result is not None:
            self._repo.log_classification(
                ticket_id=created.id,
                result=classification_result,
                triggered_by=triggered_by,
            )
        return created

    def get_ticket(self, ticket_id: str) -> Ticket | None:
        """Retrieve a single ticket by ID."""
        return self._repo.get_by_id(ticket_id)

    def list_tickets(
        self,
        category: TicketCategory | str | None = None,
        priority: TicketPriority | str | None = None,
        status: TicketStatus | str | None = None,
        assigned_to: str | None = None,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Return paginated and filtered tickets with total count metadata."""
        items, total = self._repo.list_tickets(
            category=category,
            priority=priority,
            status=status,
            assigned_to=assigned_to,
            search=search,
            limit=limit,
            offset=offset,
        )
        return {
            "items": items,
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    def update_ticket(self, ticket_id: str, data: TicketUpdate) -> Ticket | None:
        """Apply partial or full updates, tracking manual overrides and resolved_at."""
        existing = self._repo.get_by_id(ticket_id)
        if existing is None:
            return None

        updates = data.model_dump(exclude_unset=True)
        now = datetime.now(timezone.utc)

        manual_override = existing.classification_overridden
        if (
            "category" in updates
            and updates["category"] is not None
            and updates["category"] != existing.category
        ) or (
            "priority" in updates
            and updates["priority"] is not None
            and updates["priority"] != existing.priority
        ):
            manual_override = True

        merged: dict[str, Any] = existing.model_dump()
        for field_name, value in updates.items():
            if field_name == "assigned_to":
                merged[field_name] = value
            elif value is not None:
                merged[field_name] = value

        new_status = TicketStatus(merged["status"])
        if new_status in _RESOLVED_STATUSES:
            merged["resolved_at"] = existing.resolved_at or now
        else:
            merged["resolved_at"] = None

        merged["updated_at"] = now
        merged["classification_overridden"] = manual_override

        updated_ticket = Ticket.model_validate(merged)
        return self._repo.update(updated_ticket)

    def delete_ticket(self, ticket_id: str) -> bool:
        """Delete a ticket by ID (cascading to classification logs)."""
        return self._repo.delete(ticket_id)

    def auto_classify_ticket(
        self,
        ticket_id: str,
        triggered_by: str = "manual_endpoint",
        force: bool = True,
    ) -> ClassificationResult | None:
        """Run auto-classifier on an existing ticket and persist the result."""
        existing = self._repo.get_by_id(ticket_id)
        if existing is None:
            return None

        if not force and existing.classification_overridden:
            return ClassificationResult(
                ticket_id=existing.id,
                category=existing.category,
                priority=existing.priority,
                confidence=(
                    existing.classification_confidence
                    if existing.classification_confidence is not None
                    else 0.35
                ),
                reasoning=(
                    existing.classification_reasoning
                    or "Classification was manually overridden; skipped because force=false."
                ),
                keywords_found=existing.classification_keywords,
            )

        result = self._classifier.classify(
            subject=existing.subject,
            description=existing.description,
            ticket_id=existing.id,
        )

        updated = existing.model_copy(
            update={
                "category": result.category,
                "priority": result.priority,
                "classification_confidence": result.confidence,
                "classification_reasoning": result.reasoning,
                "classification_keywords": result.keywords_found,
                "classification_overridden": False,
                "updated_at": datetime.now(timezone.utc),
            }
        )
        self._repo.update(updated)
        self._repo.log_classification(
            ticket_id=existing.id,
            result=result,
            triggered_by=triggered_by,
        )
        return result

    def import_tickets(
        self,
        content: bytes,
        filename: str | None,
        content_type: str | None,
        auto_classify: bool = False,
        fmt: str | None = None,
    ) -> ImportSummary:
        """Parse and import tickets from CSV, JSON, or XML with partial-failure reporting."""
        resolved_fmt = fmt.strip().lower() if fmt else detect_format(filename, content_type)
        parsed_rows = parse_tickets(content, resolved_fmt)

        imported_ids: list[str] = []
        errors: list[ImportErrorDetail] = []
        failed = 0

        for row in parsed_rows:
            if row.ticket is not None:
                created = self.create_ticket(
                    row.ticket,
                    auto_classify=auto_classify,
                    triggered_by="bulk_import",
                )
                imported_ids.append(created.id)
            else:
                failed += 1
                errors.extend(row.errors)

        return ImportSummary(
            total=len(parsed_rows),
            successful=len(imported_ids),
            failed=failed,
            imported_ids=imported_ids,
            errors=errors,
        )
