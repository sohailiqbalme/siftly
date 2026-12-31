"""Typed allowlisted read-only tools with per-call permissions (P07-021..033).

One job: the only way a planner (never a model) may fetch data for an
answer. Every tool is named in a fixed allowlist, takes a typed
pydantic input, declares the permission it needs, and runs through an
executor that checks that permission on every call, bounds the number
of calls and the wall-clock time, and returns partial results — one
tool failing or being denied never kills the others and never
fabricates a value. There is no model-authored SQL and no arbitrary
network: inputs carrying SQL or URL fields are rejected, write-shaped
tool names cannot be registered, and handlers are injected by server
code only. Tools with no licensed/connected source (news, macro
values, personal research without the owner's permission) return an
honest not-available result.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

ToolName = Literal[
    "company_lookup",
    "statements",
    "metrics",
    "peers",
    "historical_changes",
    "risk",
    "screens",
    "filings",
    "product_help",
    "education",
    "news",
    "macro_data",
    "personal_research",
]

TOOL_NAMES: tuple[str, ...] = (
    "company_lookup",
    "statements",
    "metrics",
    "peers",
    "historical_changes",
    "risk",
    "screens",
    "filings",
    "product_help",
    "education",
    "news",
    "macro_data",
    "personal_research",
)

# Permission each tool needs on every call. Public help/education need
# none; company data needs an authenticated caller; personal research
# needs the owner's own permission and is never available to another
# account. News/macro additionally need a licensed source, which is
# not connected, so their handlers stay unregistered (not available).
TOOL_PERMISSIONS: dict[str, str] = {
    "company_lookup": "authenticated",
    "statements": "authenticated",
    "metrics": "authenticated",
    "peers": "authenticated",
    "historical_changes": "authenticated",
    "risk": "authenticated",
    "screens": "authenticated",
    "filings": "authenticated",
    "product_help": "public",
    "education": "public",
    "news": "licensed_source",
    "macro_data": "licensed_source",
    "personal_research": "owner",
}

_WRITE_SHAPED = re.compile(
    r"(create|update|delete|insert|drop|write|send|post|pay|trade|buy|sell)", re.IGNORECASE
)
_FORBIDDEN_ARG_KEYS = frozenset({"sql", "query_sql", "url", "uri", "endpoint", "headers", "script"})


class ToolInput(BaseModel):
    """Typed input shared by the allowlisted tools (extra keys forbidden)."""

    model_config = ConfigDict(extra="forbid")

    company_id: str | None = Field(default=None, min_length=1, max_length=128)
    peer_company_ids: list[str] = Field(default_factory=list, max_length=20)
    metric_ids: list[str] = Field(default_factory=list, max_length=30)
    period_year: int | None = Field(default=None, ge=1900, le=2100)
    question: str = Field(default="", max_length=1000)
    limit: int = Field(default=5, ge=1, le=20)


@dataclass(frozen=True)
class ToolContext:
    """Caller identity and permissions, checked on every call."""

    user_id: str | None = None
    authenticated: bool = False
    licensed_source: bool = False
    owner_id: str | None = None

    def permits(self, permission: str) -> bool:
        """True when this caller holds `permission` right now."""
        if permission == "public":
            return True
        if permission == "authenticated":
            return self.authenticated and self.user_id is not None
        if permission == "licensed_source":
            return self.authenticated and self.licensed_source
        if permission == "owner":
            return (
                self.authenticated
                and self.user_id is not None
                and self.owner_id is not None
                and self.user_id == self.owner_id
            )
        return False


@dataclass(frozen=True)
class ToolResult:
    """One tool outcome: ok, not_available, denied, or error.

    `data` is a bounded JSON-shaped summary from the handler (ids,
    counts, evidence references) — never raw licensed payloads and
    never a personal record for another account.
    """

    tool: str
    status: Literal["ok", "not_available", "denied", "error", "timeout"]
    data: dict[str, object] = field(default_factory=dict)
    reason: str = ""


ToolHandler = Callable[[ToolInput, ToolContext], ToolResult]


@dataclass
class ToolExecutor:
    """Bounded executor over injected read-only handlers."""

    handlers: dict[str, ToolHandler] = field(default_factory=dict)
    max_calls: int = 8
    timeout_seconds: float = 5.0
    _calls: int = field(default=0, init=False)

    def register(self, name: str, handler: ToolHandler) -> None:
        """Register one allowlisted read-only handler (server code only)."""
        if name not in TOOL_NAMES:
            raise ValueError(f"tool {name!r} is not on the allowlist")
        if _WRITE_SHAPED.search(name):
            raise ValueError(f"tool {name!r} is write-shaped; tools are read-only")
        self.handlers[name] = handler

    def call(
        self,
        name: str,
        raw_input: dict[str, object] | ToolInput,
        context: ToolContext,
    ) -> ToolResult:
        """Run one tool with per-call permission and bounds checks."""
        if name not in TOOL_NAMES:
            return ToolResult(name, "denied", reason="tool is not on the allowlist")
        if self._calls >= self.max_calls:
            return ToolResult(name, "error", reason="tool call budget exhausted")
        if isinstance(raw_input, dict):
            forbidden = _FORBIDDEN_ARG_KEYS & {key.lower() for key in raw_input}
            if forbidden:
                return ToolResult(
                    name, "denied", reason=f"forbidden argument(s): {sorted(forbidden)}"
                )
            try:
                tool_input = ToolInput.model_validate(raw_input)
            except ValidationError:
                return ToolResult(name, "error", reason="invalid tool input")
        else:
            tool_input = raw_input
        permission = TOOL_PERMISSIONS[name]
        if not context.permits(permission):
            return ToolResult(name, "denied", reason=f"permission {permission} not held")
        handler = self.handlers.get(name)
        if handler is None:
            return ToolResult(
                name,
                "not_available",
                reason="no licensed or connected source for this tool",
            )
        self._calls += 1
        started = time.monotonic()
        try:
            result = handler(tool_input, context)
        except Exception:  # fault isolation: partial results, never a crash
            return ToolResult(name, "error", reason="tool failed; result not available")
        if time.monotonic() - started > self.timeout_seconds:
            return ToolResult(name, "timeout", reason="tool exceeded its time bound")
        if result.tool != name:
            return ToolResult(name, "error", reason="handler returned a mismatched result")
        return result

    def call_many(
        self,
        calls: list[tuple[str, dict[str, object] | ToolInput]],
        context: ToolContext,
    ) -> list[ToolResult]:
        """Run planned calls in order; failures stay partial, never fatal."""
        return [self.call(name, raw, context) for name, raw in calls]
