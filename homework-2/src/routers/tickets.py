"""REST API routes for support ticket CRUD, bulk import, and auto-classification."""

from __future__ import annotations

from typing import Any

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)

from src.models.ticket import (
    ClassificationResult,
    ImportSummary,
    Ticket,
    TicketCategory,
    TicketCreate,
    TicketPriority,
    TicketStatus,
    TicketUpdate,
)
from src.services.importers import ImportParseError
from src.services.ticket_service import TicketService

router = APIRouter(prefix="/tickets", tags=["tickets"])


def get_ticket_service(request: Request) -> TicketService:
    """Resolve the application-scoped TicketService instance."""
    return request.app.state.ticket_service


@router.post("", response_model=Ticket, status_code=status.HTTP_201_CREATED)
def create_ticket(
    payload: TicketCreate,
    auto_classify: bool = Query(default=False),
    service: TicketService = Depends(get_ticket_service),
) -> Ticket:
    """Create a new support ticket, optionally auto-classifying it."""
    return service.create_ticket(payload, auto_classify=auto_classify)


@router.post("/import", response_model=ImportSummary, status_code=status.HTTP_200_OK)
async def import_tickets(
    request: Request,
    file: UploadFile | None = File(default=None),
    auto_classify: bool = Query(default=False),
    fmt: str | None = Query(default=None, alias="format"),
    service: TicketService = Depends(get_ticket_service),
) -> ImportSummary:
    """Bulk-import support tickets from CSV, JSON, or XML (multipart or raw body)."""
    if file is not None:
        content = await file.read()
        filename = file.filename
        content_type = file.content_type
    else:
        content = await request.body()
        filename = None
        content_type = request.headers.get("content-type")

    try:
        return service.import_tickets(
            content=content,
            filename=filename,
            content_type=content_type,
            auto_classify=auto_classify,
            fmt=fmt,
        )
    except ImportParseError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.get("", status_code=status.HTTP_200_OK)
def list_tickets(
    category: TicketCategory | None = None,
    priority: TicketPriority | None = None,
    status_filter: TicketStatus | None = Query(default=None, alias="status"),
    assigned_to: str | None = None,
    search: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    service: TicketService = Depends(get_ticket_service),
) -> dict[str, Any]:
    """List support tickets with optional filters and pagination."""
    return service.list_tickets(
        category=category,
        priority=priority,
        status=status_filter,
        assigned_to=assigned_to,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get("/{ticket_id}", response_model=Ticket, status_code=status.HTTP_200_OK)
def get_ticket(
    ticket_id: str,
    service: TicketService = Depends(get_ticket_service),
) -> Ticket:
    """Retrieve a single support ticket by ID."""
    ticket = service.get_ticket(ticket_id)
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket '{ticket_id}' not found",
        )
    return ticket


@router.put("/{ticket_id}", response_model=Ticket, status_code=status.HTTP_200_OK)
def update_ticket(
    ticket_id: str,
    payload: TicketUpdate,
    service: TicketService = Depends(get_ticket_service),
) -> Ticket:
    """Update fields on an existing support ticket."""
    updated = service.update_ticket(ticket_id, payload)
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket '{ticket_id}' not found",
        )
    return updated


@router.delete("/{ticket_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_ticket(
    ticket_id: str,
    service: TicketService = Depends(get_ticket_service),
) -> Response:
    """Delete a support ticket and its associated classification logs."""
    deleted = service.delete_ticket(ticket_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket '{ticket_id}' not found",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{ticket_id}/auto-classify",
    response_model=ClassificationResult,
    status_code=status.HTTP_200_OK,
)
def auto_classify_ticket(
    ticket_id: str,
    force: bool = Query(default=True),
    service: TicketService = Depends(get_ticket_service),
) -> ClassificationResult:
    """Run rule-based auto-classification on an existing support ticket."""
    result = service.auto_classify_ticket(
        ticket_id=ticket_id,
        triggered_by="manual_endpoint",
        force=force,
    )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket '{ticket_id}' not found",
        )
    return result
