"""FastAPI application factory, middleware, exception handlers, and health route."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.config import get_settings
from src.database import Database
from src.repositories.ticket_repository import TicketRepository
from src.routers.tickets import router as tickets_router
from src.services.classifier import TicketClassifier
from src.services.ticket_service import TicketService


def create_app(db_path: str | None = None) -> FastAPI:
    """Create and configure a FastAPI application instance."""
    settings = get_settings()
    resolved_db_path = db_path if db_path is not None else settings.database_path

    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    app = FastAPI(
        title="Intelligent Customer Support System API",
        version="1.0.0",
        description=(
            "REST API for multi-format support ticket ingestion, CRUD management, "
            "and deterministic rule-based auto-classification."
        ),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "*",
        ],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    db = Database(resolved_db_path)
    db.init_schema()
    repo = TicketRepository(db)
    classifier = TicketClassifier()
    ticket_service = TicketService(repo=repo, classifier=classifier)

    app.state.db = db
    app.state.repo = repo
    app.state.classifier = classifier
    app.state.ticket_service = ticket_service

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=400,
            content={
                "error": "Validation Error",
                "detail": "Request validation failed",
                "details": jsonable_encoder(exc.errors()),
            },
        )

    @app.get("/health", tags=["health"])
    def health_check() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(tickets_router)
    return app


app = create_app()
