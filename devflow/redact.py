"""Small redaction helpers for public output and error evidence."""

from __future__ import annotations

import re
from urllib.parse import urlparse, urlunparse

URL_USERINFO_RE = re.compile(r"(?i)(https?://)([^/\s@]+@)")
AUTH_HEADER_RE = re.compile(r"(?i)((?:proxy-)?authorization\s*:\s*)[^\r\n]+")
TOKEN_ASSIGN_RE = re.compile(r"(?i)((?:token|access_token|api[_-]?key|password)\s*[=:]\s*)\S+")
TOKEN_VALUE_RE = re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{10,}|github_pat_[A-Za-z0-9_]{10,})\b")


def sanitize_remote_url(url: str) -> str:
    """Remove credentials from a git remote URL before writing it to output."""
    value = url.strip()
    if not value:
        return value
    if "://" in value:
        parsed = urlparse(value)
        if parsed.hostname is None:
            return URL_USERINFO_RE.sub(r"\1", value)
        host = parsed.hostname
        if parsed.port:
            host = "%s:%d" % (host, parsed.port)
        path = parsed.path
        # Drop query and fragment: they may carry credentials or ephemeral tokens.
        return urlunparse((parsed.scheme, host, path, "", "", ""))
    if "@" in value:
        # Keep the conventional SSH user; strip credential-bearing userinfo.
        prefix, rest = value.split("@", 1)
        if prefix in {"git", "hg"}:
            return value
        return rest
    return value


def redact_text(text: str) -> str:
    if not text:
        return ""
    value = URL_USERINFO_RE.sub(r"\1", text)
    value = AUTH_HEADER_RE.sub(r"\1[redacted]", value)
    value = TOKEN_ASSIGN_RE.sub(r"\1[redacted]", value)
    value = TOKEN_VALUE_RE.sub("[redacted-token]", value)
    return value
