"""Application configuration loaded from environment variables."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _as_bool(value: str, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Config:
    """Centralized configuration for Flask, MySQL, and the C++ graph engine."""

    # Flask settings
    FLASK_HOST: str = os.getenv("FLASK_HOST", "0.0.0.0")
    FLASK_PORT: int = int(os.getenv("FLASK_PORT", "5001"))
    FLASK_DEBUG: bool = _as_bool(os.getenv("FLASK_DEBUG"), default=True)
    CORS_ORIGINS: str = os.getenv("CORS_ORIGINS", "*")

    # MySQL settings
    MYSQL_HOST: str = os.getenv("MYSQL_HOST", "127.0.0.1")
    MYSQL_PORT: int = int(os.getenv("MYSQL_PORT", "3306"))
    MYSQL_USER: str = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD: str = os.getenv("MYSQL_PASSWORD", "")
    MYSQL_DATABASE: str = os.getenv("MYSQL_DATABASE", "contact_tracing")
    MYSQL_POOL_SIZE: int = int(os.getenv("MYSQL_POOL_SIZE", "5"))

    # Graph logic settings
    EXPOSURE_MAX_DEPTH: int = int(os.getenv("EXPOSURE_MAX_DEPTH", "2"))
    CPP_BUILD_ON_MISSING: bool = _as_bool(os.getenv("CPP_BUILD_ON_MISSING"), default=True)
