"""Unit tests for ticket Pydantic models, enums, and settings."""

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from src.config import Settings, get_settings
from src.models.ticket import (
    ClassificationResult,
    DeviceType,
    ImportErrorDetail,
    ImportSummary,
    Ticket,
    TicketCategory,
    TicketCreate,
    TicketMetadata,
    TicketPriority,
    TicketSource,
    TicketStatus,
    TicketUpdate,
)


def _valid_payload(**overrides):
    base = {
        "customer_id": "CUST-1001",
        "customer_email": "alice@example.com",
        "customer_name": "Alice Smith",
        "subject": "Cannot sign in to dashboard",
        "description": "Whenever I enter my credentials and 2FA code, the login page loops back.",
    }
    base.update(overrides)
    return base


def test_valid_ticket_create_defaults():
    ticket = TicketCreate(**_valid_payload())
    assert ticket.customer_id == "CUST-1001"
    assert ticket.customer_email == "alice@example.com"
    assert ticket.customer_name == "Alice Smith"
    assert ticket.category is None
    assert ticket.priority is None
    assert ticket.status == TicketStatus.NEW
    assert ticket.assigned_to is None
    assert ticket.tags == []
    assert ticket.auto_classify is False
    assert ticket.metadata == TicketMetadata(
        source=TicketSource.WEB_FORM,
        browser="Unknown",
        device_type=DeviceType.DESKTOP,
    )


def test_invalid_email_rejected():
    with pytest.raises(ValidationError) as exc_info:
        TicketCreate(**_valid_payload(customer_email="not-an-email"))
    assert "customer_email" in str(exc_info.value)


def test_subject_length_bounds():
    # Empty, whitespace-only, and >200 chars must fail
    for bad_subject in ["", "   ", "\t\n  ", "a" * 201]:
        with pytest.raises(ValidationError):
            TicketCreate(**_valid_payload(subject=bad_subject))

    # 1-char and 200-char (including surrounding whitespace that trims cleanly) must pass
    min_ticket = TicketCreate(**_valid_payload(subject="  A  "))
    assert min_ticket.subject == "A"

    max_ticket = TicketCreate(**_valid_payload(subject="x" * 200))
    assert len(max_ticket.subject) == 200


def test_description_length_bounds():
    # <10 chars, whitespace-only >=10 chars, and >2000 chars must fail
    for bad_description in ["short txt", "          ", "   abc   ", "d" * 2001]:
        with pytest.raises(ValidationError):
            TicketCreate(**_valid_payload(description=bad_description))

    # 10-char and 2000-char must pass
    min_ticket = TicketCreate(**_valid_payload(description="  1234567890  "))
    assert min_ticket.description == "1234567890"

    max_ticket = TicketCreate(**_valid_payload(description="d" * 2000))
    assert len(max_ticket.description) == 2000


def test_invalid_category_enum_rejected():
    with pytest.raises(ValidationError):
        TicketCreate(**_valid_payload(category="unknown_category"))


def test_invalid_priority_enum_rejected():
    with pytest.raises(ValidationError):
        TicketCreate(**_valid_payload(priority="super_urgent"))


def test_invalid_status_enum_rejected():
    with pytest.raises(ValidationError):
        TicketCreate(**_valid_payload(status="archived"))


def test_metadata_validation():
    # Invalid source
    with pytest.raises(ValidationError):
        TicketCreate(
            **_valid_payload(
                metadata={"source": "pigeon", "browser": "Chrome", "device_type": "desktop"}
            )
        )

    # Invalid device_type
    with pytest.raises(ValidationError):
        TicketCreate(
            **_valid_payload(
                metadata={"source": "email", "browser": "Safari", "device_type": "smartwatch"}
            )
        )

    # Valid metadata
    ticket = TicketCreate(
        **_valid_payload(
            metadata={"source": "chat", "browser": "  Firefox 132  ", "device_type": "mobile"}
        )
    )
    assert ticket.metadata.source == TicketSource.CHAT
    assert ticket.metadata.browser == "Firefox 132"
    assert ticket.metadata.device_type == DeviceType.MOBILE


def test_tags_whitespace_normalization():
    ticket = TicketCreate(
        **_valid_payload(tags=["  login ", "", "   ", "2fa", "  urgent  ", "login"])
    )
    assert ticket.tags == ["login", "2fa", "urgent"]


def test_ticket_update_partial_fields():
    update = TicketUpdate(priority=TicketPriority.URGENT, status=TicketStatus.IN_PROGRESS)
    assert update.priority == TicketPriority.URGENT
    assert update.status == TicketStatus.IN_PROGRESS
    assert update.subject is None
    assert update.description is None
    assert update.category is None

    # Validators still fire on provided fields
    with pytest.raises(ValidationError):
        TicketUpdate(subject="   ")

    with pytest.raises(ValidationError):
        TicketUpdate(description="too short")


def test_customer_id_and_name_cannot_be_blank():
    with pytest.raises(ValidationError):
        TicketCreate(**_valid_payload(customer_id="   "))

    with pytest.raises(ValidationError):
        TicketCreate(**_valid_payload(customer_name="   "))


def test_full_ticket_classification_and_import_models():
    now = datetime.now(timezone.utc)
    ticket = Ticket(
        id="550e8400-e29b-41d4-a716-446655440000",
        customer_id="CUST-1001",
        customer_email="alice@example.com",
        customer_name="Alice Smith",
        subject="Invoice error",
        description="My latest monthly invoice has a duplicate charge of $49.",
        category=TicketCategory.BILLING_QUESTION,
        priority=TicketPriority.HIGH,
        status=TicketStatus.NEW,
        created_at=now,
        updated_at=now,
        classification_confidence=0.87,
        classification_reasoning="Matched billing keywords",
        classification_keywords=["invoice", "charge"],
    )
    assert ticket.resolved_at is None
    assert ticket.classification_overridden is False

    result = ClassificationResult(
        ticket_id=ticket.id,
        category=TicketCategory.BILLING_QUESTION,
        priority=TicketPriority.HIGH,
        confidence=0.87,
        reasoning="Matched billing keywords",
        keywords_found=["invoice", "charge"],
    )
    assert 0.0 <= result.confidence <= 1.0

    with pytest.raises(ValidationError):
        ClassificationResult(
            ticket_id=ticket.id,
            category=TicketCategory.OTHER,
            priority=TicketPriority.LOW,
            confidence=1.5,
            reasoning="Invalid confidence",
            keywords_found=[],
        )

    summary = ImportSummary(
        total=2,
        successful=1,
        failed=1,
        imported_ids=[ticket.id],
        errors=[ImportErrorDetail(row=2, field="customer_email", message="Invalid email")],
    )
    assert summary.total == 2
    assert summary.errors[0].row == 2


def test_settings_env_override(monkeypatch):
    monkeypatch.delenv("TICKETS_DB_PATH", raising=False)
    default_settings = get_settings()
    assert isinstance(default_settings, Settings)
    assert default_settings.database_path == "tickets.db"

    monkeypatch.setenv("TICKETS_DB_PATH", "custom_tickets.db")
    custom_settings = get_settings()
    assert custom_settings.database_path == "custom_tickets.db"
