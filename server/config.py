"""Environment-driven configuration for the Nonaga development server."""

import os
from dataclasses import dataclass
from typing import Mapping

from dotenv import load_dotenv


@dataclass(frozen=True)
class ServerSettings:
    host: str
    port: int
    debug: bool
    cors_allowed_origins: tuple[str, ...]


def _parse_bool(value: str, variable_name: str) -> bool:
    normalised = value.strip().lower()
    if normalised in {"1", "true", "yes", "on"}:
        return True
    if normalised in {"0", "false", "no", "off"}:
        return False
    raise ValueError(
        f"{variable_name} must be one of: true, false, 1, 0, yes, no, on, off."
    )


def _parse_port(value: str) -> int:
    try:
        port = int(value)
    except ValueError as exc:
        raise ValueError("NONAGA_PORT must be an integer.") from exc

    if not 1 <= port <= 65535:
        raise ValueError("NONAGA_PORT must be between 1 and 65535.")
    return port


def _parse_origins(value: str) -> tuple[str, ...]:
    origins = tuple(origin.strip() for origin in value.split(",") if origin.strip())
    if not origins:
        raise ValueError("NONAGA_CORS_ALLOWED_ORIGINS must contain at least one origin.")
    return origins


def load_settings(environ: Mapping[str, str] | None = None) -> ServerSettings:
    if environ is None:
        load_dotenv()
        environ = os.environ

    host = environ.get("NONAGA_HOST", "127.0.0.1").strip()
    if not host:
        raise ValueError("NONAGA_HOST must not be empty.")

    port = _parse_port(environ.get("NONAGA_PORT", "5000"))
    debug = _parse_bool(environ.get("NONAGA_DEBUG", "false"), "NONAGA_DEBUG")

    default_origins = f"http://127.0.0.1:{port},http://localhost:{port}"
    cors_allowed_origins = _parse_origins(
        environ.get("NONAGA_CORS_ALLOWED_ORIGINS", default_origins)
    )

    return ServerSettings(
        host=host,
        port=port,
        debug=debug,
        cors_allowed_origins=cors_allowed_origins,
    )


settings = load_settings()
