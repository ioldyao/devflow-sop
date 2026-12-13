"""Write outcome vocabulary and reporting.

A write is confirmed only by a post-write read that matches the target
repository, issue, field, and expected value. A 2xx response alone is not
confirmation, and an unknown result is neither success nor failure.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

CONFIRMED_SUCCESS = "confirmed_success"
CONFIRMED_FAILURE = "confirmed_failure"
PARTIAL_SUCCESS = "partial_success"
UNKNOWN = "unknown"
OUTCOMES = (CONFIRMED_SUCCESS, CONFIRMED_FAILURE, PARTIAL_SUCCESS, UNKNOWN)


@dataclass
class WriteReport:
    operation: str
    target: dict[str, Any]
    requested: dict[str, Any]
    verified: list[str] = field(default_factory=list)
    unverified: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    evidence: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    reconciliation: dict[str, Any] | None = None

    @property
    def outcome(self) -> str:
        if self.verified and not self.unverified and not self.failed:
            return CONFIRMED_SUCCESS
        if self.verified and (self.unverified or self.failed):
            return PARTIAL_SUCCESS
        if not self.verified and self.unverified:
            return UNKNOWN
        if not self.verified and self.failed:
            return CONFIRMED_FAILURE
        return UNKNOWN

    def to_dict(self) -> dict[str, Any]:
        result = {
            "ok": self.outcome == CONFIRMED_SUCCESS,
            "operation": self.operation,
            "outcome": self.outcome,
            "target": self.target,
            "requested": self.requested,
            "verified": self.verified,
            "unverified": self.unverified,
            "failed": self.failed,
            "evidence": self.evidence,
            "warnings": self.warnings,
        }
        if self.reconciliation is not None:
            result["reconciliation"] = self.reconciliation
        return result

    def mark_verified(self, item: str) -> None:
        if item not in self.verified:
            self.verified.append(item)

    def mark_unverified(self, item: str) -> None:
        if item not in self.unverified:
            self.unverified.append(item)

    def mark_failed(self, item: str) -> None:
        if item not in self.failed:
            self.failed.append(item)
