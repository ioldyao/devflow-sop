"""Read-only Issue Contract evidence and duplicate-candidate audit.

This module deliberately does not produce READY/NEEDS_CONTRACT_WORK/BLOCKED/
NO_ACTION verdicts. Semantic readiness judgment belongs to the Skill.
"""

from __future__ import annotations

import re
from typing import Any

from .capabilities import discover_capabilities
from .config import ConfigResult
from .errors import DevflowError
from .identity import IdentityResult
from .status import build_status
from .transport import Transport

HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)
LINK_RE = re.compile(r"https?://[^\s)>\]]+")
WORD_RE = re.compile(r"\b\w+\b")
TITLE_WORD_RE = re.compile(r"[A-Za-z0-9]{4,}")
STOPWORDS = {
    "this", "that", "with", "from", "into", "issue", "task", "feature",
    "design", "implement", "implementation", "support", "using", "over",
}


def extract_contract_structure(body: str) -> dict[str, Any]:
    headings = [match.group(2).strip() for match in HEADING_RE.finditer(body)]
    folded = body.casefold()
    heading_text = "\n".join(headings).casefold()

    def present(words: tuple[str, ...]) -> bool:
        return any(word in folded or word in heading_text for word in words)

    return {
        "headings": headings,
        "word_count": len(WORD_RE.findall(body)),
        "links": sorted(set(LINK_RE.findall(body))),
        "keyword_presence": {
            "problem": present(("problem", "currently", "pain")),
            "why": present(("why", "motivation", "because")),
            "outcome": present(("outcome", "expected", "should")),
            "acceptance": present(("acceptance", "done when", "success criteria")),
            "current_snapshot": present(("current snapshot",)),
        },
        "semantic_verdict": "not_evaluated_by_tool",
        "note": "Headings and keywords are hints only; readiness is a semantic judgment.",
    }


def duplicate_candidates(
    transport: Transport,
    full_name: str,
    issue: dict[str, Any],
    max_results: int = 5,
    search_terms: list[str] | None = None,
) -> dict[str, Any]:
    supplied = [term.strip() for term in (search_terms or []) if term.strip()]
    if supplied:
        terms = supplied
        query_source = "skill_terms"
    else:
        title = str(issue.get("title") or "")
        terms = []
        for token in TITLE_WORD_RE.findall(title):
            lowered = token.casefold()
            if lowered in STOPWORDS or lowered in terms:
                continue
            terms.append(lowered)
            if len(terms) == 4:
                break
        query_source = "title_tokens"
    if not terms:
        return {
            "state": "not_run",
            "items": [],
            "query": None,
            "query_source": query_source,
            "incomplete_results": None,
            "error": None,
        }
    query = "repo:%s is:issue %s" % (full_name, " ".join(terms))
    try:
        data = transport.rest_get("/search/issues", {"q": query, "per_page": max_results})
    except DevflowError as exc:
        return {
            "state": "unknown",
            "items": [],
            "query": query,
            "query_source": query_source,
            "incomplete_results": None,
            "error": exc.to_dict(),
        }
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        return {
            "state": "unknown",
            "items": [],
            "query": query,
            "query_source": query_source,
            "incomplete_results": None,
            "error": {"code": "PARSE_ERROR", "message": "search response invalid"},
        }
    items = []
    for item in data["items"]:
        if not isinstance(item, dict) or item.get("number") == issue.get("number"):
            continue
        items.append(
            {
                "number": item.get("number"),
                "title": item.get("title"),
                "state": item.get("state"),
                "url": item.get("html_url"),
            }
        )
    incomplete = data.get("incomplete_results")
    state = "incomplete" if incomplete is True else "known" if items else "no_candidates"
    return {
        "state": state,
        "items": items,
        "query": query,
        "query_source": query_source,
        "incomplete_results": incomplete,
        "error": None,
    }


def build_audit(
    transport: Transport,
    identity: IdentityResult,
    config: ConfigResult,
    issue_number: int,
    capabilities: dict[str, Any] | None = None,
    search_terms: list[str] | None = None,
) -> dict[str, Any]:
    if capabilities is None:
        capabilities = discover_capabilities(transport, identity, config, sample_issue=issue_number)
    status = build_status(
        transport,
        identity,
        config,
        issue_number,
        capabilities=capabilities,
        include_body=True,
    )
    body = status["issue"].get("body") or ""
    structure = extract_contract_structure(body)
    duplicates = duplicate_candidates(
        transport,
        identity.repository["full_name"],
        status["issue"],
        search_terms=search_terms,
    )

    unknown_facts = list(status["signals"].get("unknown_facts", []))
    readiness_evidence = {
        "unknown_facts": unknown_facts,
        "open_blockers": status["signals"].get("open_blockers", []),
        "lifecycle": status["issue"]["lifecycle"],
        "type": status["issue"]["type"],
        "risk": status["issue"]["risk"],
        "dependencies": status["issue"]["dependencies"],
        "sub_issues": status["issue"]["sub_issues"],
        "authority_mismatch": capabilities.get("authority_mismatch", False),
        "permission_counts": capabilities.get("permission_counts", {}),
        "duplicate_candidates": duplicates,
    }
    warnings = list(status.get("warnings", []))
    if duplicates.get("state") == "unknown":
        warnings.append("duplicate candidate search unavailable; duplicate judgment is unresolved")
    if duplicates.get("state") == "incomplete":
        warnings.append("duplicate search reported incomplete_results=true; candidate list is incomplete")
    return {
        "ok": True,
        "command": "audit",
        "policy_mode": config.policy_mode,
        "repository": identity.repository,
        "issue": status["issue"],
        "capabilities": capabilities,
        "status_facts": status["facts"],
        "contract_structure": structure,
        "readiness_evidence": readiness_evidence,
        "semantic_verdict": "not_evaluated_by_tool",
        "warnings": warnings,
    }
