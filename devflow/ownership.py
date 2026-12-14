"""Ownership and handoff declarations for checkpoint/resume.

This is a declaration/conflict check, not a lock or lease service.
"""

from __future__ import annotations

from typing import Any


def _logins(issue: dict[str, Any]) -> list[str]:
    values = issue.get("assignees")
    if not isinstance(values, list):
        return []
    result = []
    for value in values:
        if isinstance(value, dict) and isinstance(value.get("login"), str):
            result.append(value["login"])
        elif isinstance(value, str):
            result.append(value)
    return result


def owner_status(
    manifest: dict[str, Any] | None,
    issue: dict[str, Any],
    actor: str | None,
    *,
    agent: str | None = None,
    session: str | None = None,
    branch: str | None = None,
    checkpoint_sha: str | None = None,
    handoff_authorized: bool = False,
    manifest_historical: bool = False,
) -> dict[str, Any]:
    owner = (manifest or {}).get("owner") if isinstance((manifest or {}).get("owner"), dict) else {}
    handoff = (manifest or {}).get("handoff") if isinstance((manifest or {}).get("handoff"), dict) else {}
    owner_actor = owner.get("actor")
    owner_agent = owner.get("agent")
    owner_session = owner.get("session")
    assignees = _logins(issue)
    reasons: list[str] = []
    state = "OWNER_MATCH"
    can_continue = True

    if not owner_actor:
        state = "OWNER_UNCLAIMED"
        can_continue = False
        reasons.append("manifest has no owner declaration")
        if not assignees:
            reasons.append("issue has no assignee")
    elif bool(owner_agent) != bool(owner_session):
        state = "OWNER_CONFLICT"
        can_continue = False
        reasons.append("manifest owner agent/session declaration is incomplete")
    else:
        if len(assignees) > 1:
            state = "OWNER_CONFLICT"
            can_continue = False
            reasons.append("multiple issue assignees")
        elif assignees and owner_actor not in assignees:
            state = "OWNER_CONFLICT"
            can_continue = False
            reasons.append("manifest owner is not the issue assignee")
        if not assignees:
            reasons.append("issue has no assignee; manifest owner is the only declaration")

        handoff_state = handoff.get("state")
        target_actor = handoff.get("to_actor")
        target_agent = handoff.get("to_agent")
        target_session = handoff.get("to_session")
        pending_candidate = (
            handoff_state == "accept_pending_persistence"
            and actor is not None
            and actor == target_actor
        )
        if pending_candidate:
            state = "HANDOFF_PENDING_PERSISTENCE"
            can_continue = False
            reasons.append("accepted handoff is pending manifest persistence")
            if manifest_historical:
                state = "HANDOFF_CONFLICT"
                reasons.append("historical manifest cannot authorize current handoff persistence")
            elif handoff.get("from_actor") != owner_actor:
                state = "HANDOFF_CONFLICT"
                reasons.append("handoff source does not match the manifest owner")
            elif assignees != [target_actor]:
                state = "HANDOFF_CONFLICT"
                reasons.append("current issue assignee does not match the handoff target")
            elif target_agent and agent != target_agent:
                state = "HANDOFF_CONFLICT"
                reasons.append("handoff target agent does not match the current agent")
            elif target_session and session != target_session:
                state = "HANDOFF_CONFLICT"
                reasons.append("handoff target session does not match the current session")
            elif not handoff.get("branch"):
                state = "HANDOFF_CONFLICT"
                reasons.append("handoff branch binding is missing")
            elif handoff["branch"] != branch:
                state = "HANDOFF_CONFLICT"
                reasons.append("handoff branch does not match the current task branch")
            elif not handoff.get("checkpoint_sha"):
                state = "HANDOFF_CONFLICT"
                reasons.append("handoff checkpoint binding is missing")
            elif handoff["checkpoint_sha"] != checkpoint_sha:
                state = "HANDOFF_CONFLICT"
                reasons.append("handoff checkpoint does not match the current checkpoint")
            elif target_agent is None and (agent is not None or owner_agent is not None):
                state = "HANDOFF_CONFLICT"
                reasons.append("handoff target agent binding is missing")
            elif target_agent and agent != target_agent:
                state = "HANDOFF_CONFLICT"
                reasons.append("handoff target agent does not match the current agent")
            elif target_session is None and (session is not None or owner_session is not None):
                state = "HANDOFF_CONFLICT"
                reasons.append("handoff target session binding is missing")
            elif target_session and session != target_session:
                state = "HANDOFF_CONFLICT"
                reasons.append("handoff target session does not match the current session")
            elif not handoff_authorized:
                reasons.append("explicit handoff/takeover authorization is missing")
            else:
                can_continue = True
        elif actor is None:
            state = "OWNER_CONFLICT"
            can_continue = False
            reasons.append("authenticated actor is unknown")
        elif actor != owner_actor:
            state = "HANDOFF_REQUIRED"
            can_continue = False
            reasons.append("current actor is not the manifest owner")
        else:
            if owner_agent and agent and owner_agent != agent:
                state = "SESSION_CHANGED"
                can_continue = False
                reasons.append("agent declaration differs from manifest owner")
            elif owner_agent and not agent:
                state = "SESSION_CHANGED"
                can_continue = False
                reasons.append("manifest declares an agent but the current agent is unspecified")
            if owner_session and session and owner_session != session:
                state = "SESSION_CHANGED"
                can_continue = False
                reasons.append("session declaration differs from manifest owner")
            elif owner_session and not session:
                state = "SESSION_CHANGED"
                can_continue = False
                reasons.append("manifest declares a session but the current session is unspecified")

    return {
        "state": state,
        "can_continue_without_handoff": can_continue,
        "manifest_owner": {
            "actor": owner_actor,
            "agent": owner_agent,
            "session": owner_session,
        },
        "issue_assignees": assignees,
        "current": {"actor": actor, "agent": agent, "session": session},
        "handoff": {
            "state": handoff.get("state"),
            "from_actor": handoff.get("from_actor"),
            "to_actor": handoff.get("to_actor"),
            "to_agent": handoff.get("to_agent"),
            "to_session": handoff.get("to_session"),
        } if handoff else None,
        "reasons": reasons,
    }
