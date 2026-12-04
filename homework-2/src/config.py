"""Application configuration for the Intelligent Customer Support System."""

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    """Runtime settings loaded from environment variables."""

    database_path: str = "tickets.db"
    log_level: str = "INFO"


def get_settings() -> Settings:
    """Return Settings populated from environment variables with defaults."""
    return Settings(
        database_path=os.getenv("TICKETS_DB_PATH", "tickets.db"),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
    )
