"""Project-local installation Doctor reports."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from .config import load_config
from .distribution import load_prior_inventory
from .errors import INSTALL_SOURCE_UNVERIFIED, DevflowError
from .installation_apply import recover_journal
from .installation_contract import (
    DISTRIBUTION_PATH,
    INSTALL_MANIFEST_PATH,
    JOURNAL_PATH,
    LAUNCHER_PATH,
    canonical_json_bytes,
    sha256_bytes,
)
from .installation_fs import regular_file_state, safe_config_join, safe_join, safe_metadata_join
from .installation_manifest import load_manifest, verify_installed_files


def _host_cli_evidence() -> dict[str, Any]:
    executable = shutil.which("claude")
    if executable is None:
        return {"state": "unknown", "evidence_source": "PATH lookup", "limitation": "Claude Code CLI not found"}
    try:
        result = subprocess.run(
            [executable, "--version"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
            env={"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", "")},
        )
    except (OSError, subprocess.TimeoutExpired):
        return {"state": "unknown", "evidence_source": "claude --version", "limitation": "version command unavailable"}
    if result.returncode != 0:
        return {"state": "unknown", "evidence_source": "claude --version", "limitation": "version command failed"}
    return {
        "state": "available",
        "evidence_source": "claude --version",
        "version": result.stdout.strip()[:128],
        "limitation": "does not prove Skill discovery or invocation",
    }


def _installed_skills_report(root: Path) -> dict[str, Any]:
    skills_root = root / ".claude" / "skills"
    expected = [
        "devflow-status",
        "devflow-task",
        "devflow-design-plan",
        "devflow-implement",
        "devflow-review",
        "devflow-deliver",
        "devflow-checkpoint-resume",
    ]
    report: dict[str, Any] = {"expected": expected, "present": [], "missing": [], "unexpected": [], "links": {"state": "unknown", "broken": []}}
    if skills_root.is_symlink() or skills_root.parent.is_symlink():
        report["missing"] = expected
        report["links"] = {"state": "unsafe", "broken": []}
        return report
    if not skills_root.is_dir():
        report["missing"] = expected
        report["links"] = {"state": "unavailable", "broken": []}
        return report
    for name in expected:
        if (skills_root / name / "SKILL.md").is_file():
            report["present"].append(name)
        else:
            report["missing"].append(name)
    report["unexpected"] = sorted(
        path.name for path in skills_root.iterdir()
        if path.is_dir() and path.name != "_shared" and path.name not in expected
    )
    broken: list[dict[str, str]] = []
    import re

    for path in sorted(skills_root.rglob("*.md")):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            broken.append({"source": str(path.relative_to(root)), "target": "<unreadable>"})
            continue
        for match in re.finditer(r"\[[^\]]*\]\(([^)]+)\)", text):
            target = match.group(1).strip().split()[0].strip("<>")
            if not target or target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            resolved = (path.parent / target.split("#", 1)[0]).resolve()
            try:
                resolved.relative_to(skills_root.resolve())
            except ValueError:
                broken.append({"source": str(path.relative_to(root)), "target": target, "reason": "outside skills root"})
                continue
            if not resolved.exists():
                broken.append({"source": str(path.relative_to(root)), "target": target, "reason": "missing"})
    report["links"] = {"state": "valid" if not broken else "invalid", "broken": broken[:20]}
    report["skill_files_present"] = {
        "state": "available" if not report["missing"] else "unavailable",
        "evidence_source": "project filesystem and static links",
        "limitation": "does not prove Claude Code discovery or invocation",
    }
    return report


def doctor_local(project_root: str | Path, baseline_path: str | Path | None = None) -> dict[str, Any]:
    root = Path(project_root).resolve(strict=True)
    report: dict[str, Any] = {
        "operation": "doctor",
        "mode": "local",
        "project_root": str(root),
        "python": {"state": "available", "version": ".".join(map(str, sys.version_info[:3]))},
        "host": _host_cli_evidence(),
        "local_consistency": "unknown",
        "independent_baseline": "not_available",
        "configuration": {"path": ".devflow/config.json", "state": "missing"},
        "host_capabilities": {
            "skill_files_present": {"state": "unknown", "evidence_source": "project filesystem"},
            "claude_skill_discovery": {"state": "not_tested", "evidence_source": "none"},
            "shared_reference_access": {"state": "not_tested", "evidence_source": "none"},
            "launcher": {"state": "unknown", "evidence_source": "project filesystem"},
        },
        "writes_performed": False,
    }
    try:
        manifest_path = safe_metadata_join(root, INSTALL_MANIFEST_PATH)
        distribution_path = safe_metadata_join(root, DISTRIBUTION_PATH)
        config_path = safe_config_join(root, ".devflow/config.json")
    except DevflowError as exc:
        report["local_consistency"] = "invalid"
        report["manifest"] = {"state": "unsafe_path", "error": exc.to_dict()}
        report["journal"] = {"state": "unsafe_or_unavailable"}
        return report
    try:
        launcher = safe_join(root, LAUNCHER_PATH)
        launcher_state, _ = regular_file_state(launcher)
        launcher_ok = launcher_state == "regular"
    except DevflowError:
        launcher_ok = False
    report["host_capabilities"]["launcher"] = {
        "state": "available" if launcher_ok else "unavailable",
        "evidence_source": "project filesystem",
        "limitation": "does not by itself prove command execution",
    }
    config = load_config(config_path)
    if config_path.exists():
        report["configuration"] = {
            "path": ".devflow/config.json",
            "state": "valid" if config.valid else "invalid",
            "errors": config.errors,
            "warnings": config.warnings,
        }
    report["host"] = _host_cli_evidence()
    journal = recover_journal(root)
    report["journal"] = journal
    if not manifest_path.exists():
        journal_state = journal.get("state")
        if journal_state == "invalid_journal":
            report["local_consistency"] = "invalid"
        elif journal_state != "clean":
            report["local_consistency"] = "operation_incomplete"
        else:
            report["local_consistency"] = "missing"
        report["manifest"] = {"state": "missing"}
        report["skills"] = _installed_skills_report(root)
        return report
    try:
        manifest = load_manifest(manifest_path)
        report["manifest"] = {"state": "schema_valid", "kit": manifest["kit"]}
    except DevflowError as exc:
        report["local_consistency"] = "invalid"
        report["manifest"] = {"state": "invalid", "error": exc.to_dict()}
        report["skills"] = _installed_skills_report(root)
        return report
    local_bad: list[dict[str, Any]] = []
    try:
        local_inventory = load_prior_inventory(distribution_path)
        local_distribution_digest = sha256_bytes(distribution_path.read_bytes())
        if (
            local_inventory["version"] != manifest["kit"]["version"]
            or local_inventory["source_commit"] != manifest["kit"]["source_commit"]
            or local_distribution_digest != manifest["kit"]["distribution_sha256"]
        ):
            report["distribution"] = {"state": "invalid_or_unavailable", "error": INSTALL_SOURCE_UNVERIFIED}
            local_bad.append({"path": DISTRIBUTION_PATH, "state": "invalid"})
        else:
            manifest = load_manifest(
                manifest_path,
                inventory=local_inventory,
                distribution_digest=local_distribution_digest,
            )
            report["distribution"] = {"state": "verified_locally", "sha256": local_distribution_digest}
    except Exception as exc:
        report["distribution"] = {"state": "invalid_or_unavailable", "error": getattr(exc, "code", type(exc).__name__)}
        local_bad.append({"path": DISTRIBUTION_PATH, "state": "invalid"})
    try:
        records = verify_installed_files(root, manifest)
        report["files"] = records
        local_bad.extend(record for record in records if record["state"] != "verified")
    except Exception as exc:
        local_bad.append({"path": INSTALL_MANIFEST_PATH, "state": getattr(exc, "code", "unknown")})
    if journal.get("state") != "clean":
        local_bad.append({"path": JOURNAL_PATH, "state": "operation_incomplete"})
    if local_bad:
        report["local_consistency"] = "invalid"
    elif journal.get("state") != "clean":
        report["local_consistency"] = "operation_incomplete"
    else:
        report["local_consistency"] = "valid"
    report["independent_baseline"] = "unverified"
    if baseline_path is not None:
        try:
            baseline = load_prior_inventory(baseline_path)
            baseline_matches = (
                baseline["version"] == manifest["kit"]["version"]
                and baseline["source_commit"] == manifest["kit"]["source_commit"]
                and sha256_bytes(canonical_json_bytes(baseline)) == manifest["kit"]["distribution_sha256"]
            )
            local_path = safe_metadata_join(root, DISTRIBUTION_PATH).resolve()
            scope = "project_local" if Path(baseline_path).resolve() == local_path else "independent"
            report["baseline_scope"] = scope
            if scope == "project_local":
                report["independent_baseline"] = "unverified"
                report["baseline"] = {"path": str(baseline_path), "state": "project_local", "matches_manifest": baseline_matches}
            else:
                report["independent_baseline"] = "verified" if baseline_matches else "unverified"
                report["baseline"] = {"path": str(baseline_path), "state": "verified" if baseline_matches else "mismatch"}
        except Exception as exc:
            report["independent_baseline"] = "not_available"
            report["baseline"] = {"path": str(baseline_path), "state": "invalid", "error": getattr(exc, "code", type(exc).__name__)}
    report["skills"] = _installed_skills_report(root)
    report["host_capabilities"]["skill_files_present"] = report["skills"].get("skill_files_present", {
        "state": "available" if not local_bad else "unknown",
        "evidence_source": "manifest and project filesystem",
    })
    return report


def doctor_online(
    project_root: str | Path,
    *,
    config_path: str | Path | None = None,
    sample_issue: int | None = None,
) -> dict[str, Any]:
    """Read-only online report, reusing existing identity/auth/capability modules."""
    from .capabilities import discover_capabilities
    from .identity import resolve_identity
    from .transport import GhTransport

    root = Path(project_root).resolve(strict=True)
    try:
        selected_config = Path(config_path) if config_path else safe_config_join(root, ".devflow/config.json")
    except DevflowError as exc:
        return {
            "mode": "online",
            "state": "configuration_invalid",
            "error": exc.to_dict(),
            "writes_performed": False,
        }
    config = load_config(selected_config)
    if not config.valid:
        return {
            "mode": "online",
            "state": "configuration_invalid",
            "config": config.to_dict(),
            "writes_performed": False,
        }
    transport = GhTransport()
    try:
        identity = resolve_identity(transport, config, repo_root=root)
        capabilities = discover_capabilities(transport, identity, config, sample_issue=sample_issue)
    except Exception as exc:
        return {
            "mode": "online",
            "state": "unknown",
            "error": getattr(exc, "code", type(exc).__name__),
            "writes_performed": False,
        }
    return {
        "mode": "online",
        "state": "available",
        "identity": identity.to_dict(),
        "capabilities": capabilities,
        "authority": capabilities.get("authority"),
        "board_levels": capabilities.get("board_levels"),
        "writes_performed": False,
    }
