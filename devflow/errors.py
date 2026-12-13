"""Typed errors for read-only devflow operations."""

from __future__ import annotations

from typing import Any


CONFIG_INVALID = "CONFIG_INVALID"
CONFIG_MISSING = "CONFIG_MISSING"
TARGET_REQUIRED = "TARGET_REQUIRED"
GIT_MISSING = "GIT_MISSING"
GH_MISSING = "GH_MISSING"
AUTH_MISSING = "AUTH_MISSING"
PERMISSION_DENIED = "PERMISSION_DENIED"
PERMISSION_UNKNOWN = "PERMISSION_UNKNOWN"
RATE_LIMITED = "RATE_LIMITED"
OFFLINE = "OFFLINE"
NOT_FOUND = "NOT_FOUND"
IDENTITY_MISMATCH = "IDENTITY_MISMATCH"
PARSE_ERROR = "PARSE_ERROR"
PAGINATION_LIMIT = "PAGINATION_LIMIT"
TEMPORARILY_UNAVAILABLE = "TEMPORARILY_UNAVAILABLE"
UNSUPPORTED = "UNSUPPORTED"
GH_API_ERROR = "GH_API_ERROR"
READ_ONLY_VIOLATION = "READ_ONLY_VIOLATION"
POLICY_REFUSED = "POLICY_REFUSED"
AUTHORITY_UNAVAILABLE = "AUTHORITY_UNAVAILABLE"
CAPABILITY_MISSING = "CAPABILITY_MISSING"
RESULT_UNKNOWN = "RESULT_UNKNOWN"
PARTIAL_WRITE = "PARTIAL_WRITE"
CONFLICT = "CONFLICT"
STALE_SNAPSHOT = "STALE_SNAPSHOT"


class DevflowError(Exception):
    """An error with a stable code and non-secret diagnostic detail."""

    def __init__(self, code: str, message: str, detail: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.detail = detail or {}

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": self.message, "detail": self.detail}
