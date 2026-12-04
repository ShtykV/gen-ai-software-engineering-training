"""Pydantic v2 models and enums for support tickets, classification, and bulk import."""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, EmailStr, Field, field_validator


class TicketCategory(str, Enum):
    ACCOUNT_ACCESS = "account_access"
    TECHNICAL_ISSUE = "technical_issue"
    BILLING_QUESTION = "billing_question"
    FEATURE_REQUEST = "feature_request"
    BUG_REPORT = "bug_report"
    OTHER = "other"


class TicketPriority(str, Enum):
    URGENT = "urgent"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class TicketStatus(str, Enum):
    NEW = "new"
    IN_PROGRESS = "in_progress"
    WAITING_CUSTOMER = "waiting_customer"
    RESOLVED = "resolved"
    CLOSED = "closed"


class TicketSource(str, Enum):
    WEB_FORM = "web_form"
    EMAIL = "email"
    API = "api"
    CHAT = "chat"
    PHONE = "phone"


class DeviceType(str, Enum):
    DESKTOP = "desktop"
    MOBILE = "mobile"
    TABLET = "tablet"


def _validate_non_empty_str(value: str, field_name: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"{field_name} must not be empty or whitespace-only")
    return stripped


def _validate_length_bounds(
    value: str, field_name: str, min_len: int, max_len: int
) -> str:
    stripped = value.strip()
    if len(stripped) < min_len:
        raise ValueError(
            f"{field_name} must be at least {min_len} non-whitespace character(s)"
        )
    if len(stripped) > max_len:
        raise ValueError(f"{field_name} must be at most {max_len} characters")
    return stripped


def _normalize_tags(tags: list[str]) -> list[str]:
    seen: set[str] = set()
    normalized: list[str] = []
    for tag in tags:
        cleaned = tag.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            normalized.append(cleaned)
    return normalized


class TicketMetadata(BaseModel):
    source: TicketSource = TicketSource.WEB_FORM
    browser: str = "Unknown"
    device_type: DeviceType = DeviceType.DESKTOP

    @field_validator("browser")
    @classmethod
    def normalize_browser(cls, value: str) -> str:
        stripped = value.strip()
        return stripped if stripped else "Unknown"


class TicketCreate(BaseModel):
    customer_id: str
    customer_email: EmailStr
    customer_name: str
    subject: str
    description: str
    category: TicketCategory | None = None
    priority: TicketPriority | None = None
    status: TicketStatus = TicketStatus.NEW
    assigned_to: str | None = None
    tags: list[str] = Field(default_factory=list)
    metadata: TicketMetadata = Field(default_factory=TicketMetadata)
    auto_classify: bool = False

    @field_validator("customer_id")
    @classmethod
    def validate_customer_id(cls, value: str) -> str:
        return _validate_non_empty_str(value, "customer_id")

    @field_validator("customer_name")
    @classmethod
    def validate_customer_name(cls, value: str) -> str:
        return _validate_non_empty_str(value, "customer_name")

    @field_validator("subject")
    @classmethod
    def validate_subject(cls, value: str) -> str:
        return _validate_length_bounds(value, "subject", 1, 200)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        return _validate_length_bounds(value, "description", 10, 2000)

    @field_validator("assigned_to")
    @classmethod
    def normalize_assigned_to(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped if stripped else None

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, value: list[str]) -> list[str]:
        return _normalize_tags(value)


class TicketUpdate(BaseModel):
    customer_id: str | None = None
    customer_email: EmailStr | None = None
    customer_name: str | None = None
    subject: str | None = None
    description: str | None = None
    category: TicketCategory | None = None
    priority: TicketPriority | None = None
    status: TicketStatus | None = None
    assigned_to: str | None = None
    tags: list[str] | None = None
    metadata: TicketMetadata | None = None

    @field_validator("customer_id")
    @classmethod
    def validate_customer_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_non_empty_str(value, "customer_id")

    @field_validator("customer_name")
    @classmethod
    def validate_customer_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_non_empty_str(value, "customer_name")

    @field_validator("subject")
    @classmethod
    def validate_subject(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_length_bounds(value, "subject", 1, 200)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_length_bounds(value, "description", 10, 2000)

    @field_validator("assigned_to")
    @classmethod
    def normalize_assigned_to(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped if stripped else None

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _normalize_tags(value)


class Ticket(BaseModel):
    id: str
    customer_id: str
    customer_email: EmailStr
    customer_name: str
    subject: str
    description: str
    category: TicketCategory
    priority: TicketPriority
    status: TicketStatus
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None = None
    assigned_to: str | None = None
    tags: list[str] = Field(default_factory=list)
    metadata: TicketMetadata = Field(default_factory=TicketMetadata)
    classification_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    classification_reasoning: str | None = None
    classification_keywords: list[str] = Field(default_factory=list)
    classification_overridden: bool = False


class ClassificationResult(BaseModel):
    ticket_id: str
    category: TicketCategory
    priority: TicketPriority
    confidence: float = Field(..., ge=0.0, le=1.0)
    reasoning: str
    keywords_found: list[str] = Field(default_factory=list)


class ImportErrorDetail(BaseModel):
    row: int
    field: str
    message: str


class ImportSummary(BaseModel):
    total: int
    successful: int
    failed: int
    imported_ids: list[str] = Field(default_factory=list)
    errors: list[ImportErrorDetail] = Field(default_factory=list)
