"""Structured logs (JSON) with a request ID. One place for all logging."""

import json
import logging
import uuid
from contextvars import ContextVar

from app.core.security_guards import redact_secrets

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")


class JsonFormatter(logging.Formatter):
    """Write each log record as one JSON line."""

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            # Secret-shaped values and emails never reach the log sink.
            "message": redact_secrets(record.getMessage()),
            "request_id": request_id_var.get(),
        }
        if record.exc_info:
            entry["exc_info"] = redact_secrets(self.formatException(record.exc_info))
        return json.dumps(entry)


def configure_logging(level: str = "INFO") -> None:
    """Set up JSON logging for the whole backend. Call once at startup."""
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)


def new_request_id() -> str:
    """Make a new request ID and store it for this request. Returns the ID."""
    value = str(uuid.uuid4())
    request_id_var.set(value)
    return value
