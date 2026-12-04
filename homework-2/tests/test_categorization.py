"""Unit tests for rule-based auto-classification, priority rules, and SQLite repository."""

from datetime import datetime, timezone
import logging

import pytest

from src.database import Database
from src.models.ticket import (
    ClassificationResult,
    DeviceType,
    Ticket,
    TicketCategory,
    TicketMetadata,
    TicketPriority,
    TicketSource,
    TicketStatus,
)
from src.repositories.ticket_repository import TicketRepository
from src.services.classifier import TicketClassifier


@pytest.fixture
def classifier() -> TicketClassifier:
    return TicketClassifier()


@pytest.fixture
def repo(tmp_path) -> TicketRepository:
    db = Database(str(tmp_path / "test_tickets.db"))
    db.init_schema()
    return TicketRepository(db)


def _sample_ticket(ticket_id: str = "11111111-1111-1111-1111-111111111111", **overrides) -> Ticket:
    now = datetime.now(timezone.utc)
    data = {
        "id": ticket_id,
        "customer_id": "CUST-2001",
        "customer_email": "bob@example.com",
        "customer_name": "Bob Jones",
        "subject": "Cannot login to portal",
        "description": "My 2FA code is rejected every time I try to sign in.",
        "category": TicketCategory.ACCOUNT_ACCESS,
        "priority": TicketPriority.URGENT,
        "status": TicketStatus.NEW,
        "created_at": now,
        "updated_at": now,
        "resolved_at": None,
        "assigned_to": "agent-1",
        "tags": ["login", "2fa"],
        "metadata": TicketMetadata(
            source=TicketSource.WEB_FORM,
            browser="Chrome 130",
            device_type=DeviceType.DESKTOP,
        ),
        "classification_confidence": 0.88,
        "classification_reasoning": "Matched account_access keywords",
        "classification_keywords": ["login", "2fa"],
        "classification_overridden": False,
    }
    data.update(overrides)
    return Ticket(**data)


# --- Category classification tests (all 6 categories) ---


def test_classify_account_access(classifier: TicketClassifier):
    result = classifier.classify(
        subject="Cannot login, 2FA password reset broken",
        description="I am locked out after trying to reset password and authentication fails.",
        ticket_id="t-1",
    )
    assert result.ticket_id == "t-1"
    assert result.category == TicketCategory.ACCOUNT_ACCESS
    assert result.confidence >= 0.60


def test_classify_technical_issue(classifier: TicketClassifier):
    result = classifier.classify(
        subject="App crashes with 500 error and timeout",
        description="The dashboard freezes and throws a 500 error with high latency.",
        ticket_id="t-2",
    )
    assert result.category == TicketCategory.TECHNICAL_ISSUE
    assert result.confidence >= 0.60


def test_classify_billing_question(classifier: TicketClassifier):
    result = classifier.classify(
        subject="Double charge on my invoice, need refund",
        description="My credit card was overcharged for this month's subscription billing.",
        ticket_id="t-3",
    )
    assert result.category == TicketCategory.BILLING_QUESTION
    assert result.confidence >= 0.60


def test_classify_feature_request(classifier: TicketClassifier):
    result = classifier.classify(
        subject="Feature request: please add dark mode enhancement",
        description="It would be nice to have support for exporting reports to PDF as an improvement.",
        ticket_id="t-4",
    )
    assert result.category == TicketCategory.FEATURE_REQUEST
    assert result.confidence >= 0.60


def test_classify_bug_report(classifier: TicketClassifier):
    result = classifier.classify(
        subject="Bug report with steps to reproduce",
        description="Steps to reproduce: click save twice. Expected behavior: saved once. Actual behavior: duplicate rows.",
        ticket_id="t-5",
    )
    assert result.category == TicketCategory.BUG_REPORT
    assert result.confidence >= 0.60


def test_classify_other_fallback(classifier: TicketClassifier):
    result = classifier.classify(
        subject="Hello team, general question",
        description="Just checking on your general office hours for next Friday afternoon.",
        ticket_id="t-6",
    )
    assert result.category == TicketCategory.OTHER
    assert 0.30 <= result.confidence <= 0.50
    assert result.keywords_found == []
    assert "default" in result.reasoning.lower() or "fallback" in result.reasoning.lower() or "no category" in result.reasoning.lower()


# --- Priority classification tests (all 4 priorities) ---


@pytest.mark.parametrize(
    "text",
    [
        "Production down for all users right now",
        "I can't access my company workspace",
        "Critical database failure impacting checkout",
        "Potential security vulnerability exposed tokens",
    ],
)
def test_priority_urgent_keywords(classifier: TicketClassifier, text: str):
    result = classifier.classify(
        subject=text,
        description="Please investigate this issue immediately for our team.",
    )
    assert result.priority == TicketPriority.URGENT


@pytest.mark.parametrize(
    "text",
    [
        "This is important for our quarterly report",
        "Issue is blocking our release pipeline",
        "Need a fix asap before the client demo",
    ],
)
def test_priority_high_keywords(classifier: TicketClassifier, text: str):
    result = classifier.classify(
        subject=text,
        description="The invoice export button fails whenever we click it.",
    )
    assert result.priority == TicketPriority.HIGH


def test_priority_medium_default(classifier: TicketClassifier):
    result = classifier.classify(
        subject="Question about monthly invoice format",
        description="Could you explain the line items shown on our latest receipt?",
    )
    assert result.priority == TicketPriority.MEDIUM


@pytest.mark.parametrize(
    "text",
    [
        "Minor alignment glitch on the footer",
        "Cosmetic color tweak on the settings badge",
        "Small suggestion for tooltip wording",
    ],
)
def test_priority_low_keywords(classifier: TicketClassifier, text: str):
    result = classifier.classify(
        subject=text,
        description="Not urgent at all, just noticed this while reviewing the page.",
    )
    assert result.priority == TicketPriority.LOW


# --- Scoring, bounds, reasoning, weighting, and logging tests ---


def test_confidence_bounds_and_keywords_and_reasoning(classifier: TicketClassifier, caplog):
    with caplog.at_level(logging.INFO, logger="src.services.classifier"):
        result = classifier.classify(
            subject="Critical login password 2FA failure",
            description="Cannot access account; password reset and login keep failing with 2FA.",
            ticket_id="t-bound",
        )

    assert isinstance(result, ClassificationResult)
    assert 0.30 <= result.confidence <= 0.99
    assert result.reasoning.strip() != ""
    assert len(result.keywords_found) >= 2
    # Keywords must be deduplicated
    assert len(result.keywords_found) == len(set(result.keywords_found))
    # Decision must be logged at INFO level
    assert any("t-bound" in record.message for record in caplog.records)


def test_subject_weighted_higher_than_description(classifier: TicketClassifier):
    # Subject has 1 billing keyword ("invoice", weight 2.0)
    # Description has 1 technical keyword ("timeout", weight 1.0)
    # Subject match must win the category tie-breaker.
    result = classifier.classify(
        subject="Invoice clarification needed",
        description="I noticed a brief timeout earlier while opening the page.",
    )
    assert result.category == TicketCategory.BILLING_QUESTION


# --- Database WAL & TicketRepository tests ---


def test_database_wal_pragmas_enabled(tmp_path):
    db = Database(str(tmp_path / "wal_check.db"))
    db.init_schema()
    with db.get_connection() as conn:
        journal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        busy_timeout = conn.execute("PRAGMA busy_timeout;").fetchone()[0]
        foreign_keys = conn.execute("PRAGMA foreign_keys;").fetchone()[0]

    assert str(journal_mode).lower() == "wal"
    assert int(busy_timeout) == 5000
    assert int(foreign_keys) == 1


def test_repository_crud_filtering_and_classification_logs_cascade(repo: TicketRepository):
    t1 = _sample_ticket(
        ticket_id="aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
        subject="Cannot login to portal",
        category=TicketCategory.ACCOUNT_ACCESS,
        priority=TicketPriority.URGENT,
        status=TicketStatus.NEW,
        assigned_to="alice",
    )
    t2 = _sample_ticket(
        ticket_id="bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
        customer_id="CUST-2002",
        customer_email="carol@example.com",
        customer_name="Carol White",
        subject="Invoice refund request",
        description="Please refund the duplicate subscription invoice charge.",
        category=TicketCategory.BILLING_QUESTION,
        priority=TicketPriority.MEDIUM,
        status=TicketStatus.IN_PROGRESS,
        assigned_to="bob",
    )

    repo.create(t1)
    repo.create(t2)

    fetched = repo.get_by_id(t1.id)
    assert fetched is not None
    assert fetched.id == t1.id
    assert fetched.tags == ["login", "2fa"]
    assert fetched.metadata.source == TicketSource.WEB_FORM
    assert repo.get_by_id("non-existent-id") is None

    # List & filter
    all_items, total = repo.list_tickets()
    assert total == 2
    assert len(all_items) == 2

    filtered, filtered_total = repo.list_tickets(
        category=TicketCategory.BILLING_QUESTION,
        priority=TicketPriority.MEDIUM,
        status=TicketStatus.IN_PROGRESS,
        assigned_to="bob",
        search="refund",
    )
    assert filtered_total == 1
    assert filtered[0].id == t2.id

    # Update
    updated_t1 = t1.model_copy(
        update={
            "status": TicketStatus.RESOLVED,
            "resolved_at": datetime.now(timezone.utc),
            "classification_overridden": True,
        }
    )
    repo.update(updated_t1)
    reloaded = repo.get_by_id(t1.id)
    assert reloaded is not None
    assert reloaded.status == TicketStatus.RESOLVED
    assert reloaded.resolved_at is not None
    assert reloaded.classification_overridden is True

    # Log classification & verify cascade on delete
    log_result = ClassificationResult(
        ticket_id=t1.id,
        category=TicketCategory.ACCOUNT_ACCESS,
        priority=TicketPriority.URGENT,
        confidence=0.91,
        reasoning="Matched login and 2fa",
        keywords_found=["login", "2fa"],
    )
    repo.log_classification(t1.id, log_result, triggered_by="auto_on_create")
    logs = repo.get_classification_logs(t1.id)
    assert len(logs) == 1
    assert logs[0]["category"] == "account_access"
    assert logs[0]["triggered_by"] == "auto_on_create"
    assert logs[0]["keywords"] == ["login", "2fa"]

    # Delete cascades to classification_logs
    assert repo.delete(t1.id) is True
    assert repo.delete(t1.id) is False
    assert repo.get_by_id(t1.id) is None
    assert repo.get_classification_logs(t1.id) == []
