"""Minimal distribution/install/doctor/init CLI dispatch helpers."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .distribution import build_distribution, load_prior_inventory, verify_distribution
from .errors import INSTALL_SOURCE_UNVERIFIED, DevflowError
from .installation_apply import apply_install, apply_uninstall, apply_uninstall_completed, apply_upgrade
from .installation_contract import INSTALL_MANIFEST_PATH
from .installation_fs import safe_metadata_join
from .installation_doctor import doctor_local, doctor_online
from .installation_init import init_configured, init_template
from .installation_manifest import load_manifest
from .installation_plan import plan_install, plan_uninstall, plan_upgrade


def add_installation_parsers(subparsers: Any) -> None:
    distribution = subparsers.add_parser("distribution", help="build or verify a fixed local distribution")
    distribution_sub = distribution.add_subparsers(dest="distribution_action", required=True)
    build = distribution_sub.add_parser("build")
    build.add_argument("--root", required=True)
    build.add_argument("--output", required=True)
    build.add_argument("--version", required=True)
    build.add_argument("--source-commit", required=True)
    build.add_argument("--json", action="store_true")
    verify = distribution_sub.add_parser("verify")
    verify.add_argument("--root", required=True)
    verify.add_argument("--version", required=True)
    verify.add_argument("--source-commit", required=True)
    verify.add_argument("--distribution-sha256")
    verify.add_argument("--json", action="store_true")

    install = subparsers.add_parser("install", help="install a verified project-local distribution")
    install.add_argument("--project-root", required=True)
    install.add_argument("--source", required=True)
    install.add_argument("--version", required=True)
    install.add_argument("--source-commit", required=True)
    install.add_argument("--distribution-sha256")
    install.add_argument("--resume-journal", action="store_true")
    install_mode = install.add_mutually_exclusive_group()
    install_mode.add_argument("--dry-run", action="store_true")
    install_mode.add_argument("--apply", action="store_true")
    install.add_argument("--json", action="store_true")

    init = subparsers.add_parser("init", help="initialize project policy separately from kit installation")
    init.add_argument("--project-root", required=True)
    mode = init.add_mutually_exclusive_group(required=True)
    mode.add_argument("--template", action="store_true")
    mode.add_argument("--repository")
    init.add_argument("--integration-branch")
    init.add_argument("--lifecycle-authority", choices=["native_status", "labels"])
    init.add_argument("--classification-mode", choices=["native_fields", "labels"])
    init.add_argument("--risk-field")
    init.add_argument("--config-path")
    init.add_argument("--dry-run", action="store_true")
    init.add_argument("--apply", action="store_true")
    init.add_argument("--authorize-config", action="store_true")
    init.add_argument("--json", action="store_true")

    doctor = subparsers.add_parser("doctor", help="read-only installation and capability diagnosis")
    doctor.add_argument("--project-root", required=True)
    doctor.add_argument("--online", action="store_true")
    doctor.add_argument("--baseline", help="explicit distribution.json used as an independent baseline")
    doctor.add_argument("--json", action="store_true")
    doctor.add_argument("--sample-issue", type=int)

    upgrade = subparsers.add_parser("upgrade", help="dry-run-first upgrade from explicit source and baseline")
    upgrade.add_argument("--project-root", required=True)
    upgrade.add_argument("--source", required=True)
    upgrade.add_argument("--version", required=True)
    upgrade.add_argument("--source-commit", required=True)
    upgrade.add_argument("--distribution-sha256")
    prior = upgrade.add_mutually_exclusive_group()
    prior.add_argument("--prior-source")
    prior.add_argument("--prior-inventory")
    upgrade.add_argument("--resume-journal", action="store_true")
    upgrade_mode = upgrade.add_mutually_exclusive_group()
    upgrade_mode.add_argument("--dry-run", action="store_true")
    upgrade_mode.add_argument("--apply", action="store_true")
    upgrade.add_argument("--json", action="store_true")

    uninstall = subparsers.add_parser("uninstall", help="dry-run-first safe removal of verified owned files")
    uninstall.add_argument("--project-root", required=True)
    prior = uninstall.add_mutually_exclusive_group()
    prior.add_argument("--prior-source")
    prior.add_argument("--prior-inventory")
    uninstall.add_argument("--resume-journal", action="store_true")
    uninstall_mode = uninstall.add_mutually_exclusive_group()
    uninstall_mode.add_argument("--dry-run", action="store_true")
    uninstall_mode.add_argument("--apply", action="store_true")
    uninstall.add_argument("--json", action="store_true")


def _emit(report: dict[str, Any], as_json: bool) -> None:
    public = {key: value for key, value in report.items() if key not in {"inventory", "manifest_payload"}}
    if as_json:
        print(json.dumps(public, indent=2, sort_keys=True, ensure_ascii=False))
    else:
        print(json.dumps(public, indent=2, sort_keys=True, ensure_ascii=False))


def _read_prior(args: argparse.Namespace, project_root: Path) -> dict[str, Any]:
    if not getattr(args, "prior_source", None) and not getattr(args, "prior_inventory", None):
        raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "an explicit prior baseline is required", {})
    local_inventory = safe_metadata_join(project_root, ".devflow/distribution.json")
    if getattr(args, "prior_source", None):
        source = Path(args.prior_source).resolve(strict=True)
        inventory = verify_distribution(source)["inventory"]
        candidate = (source / ".devflow" / "distribution.json").resolve()
        scope = "project_local" if candidate == local_inventory.resolve() else "independent"
        return {"inventory": inventory, "baseline_scope": scope, "baseline_path": str(source)}
    path = Path(args.prior_inventory).resolve(strict=True)
    inventory = load_prior_inventory(path)
    scope = "project_local" if path == local_inventory.resolve() else "independent"
    return {"inventory": inventory, "baseline_scope": scope, "baseline_path": str(path)}


def _dist(args: argparse.Namespace) -> dict[str, Any]:
    source = Path(args.source).resolve(strict=True)
    distribution = verify_distribution(
        source,
        version=args.version,
        source_commit=args.source_commit,
        expected_digest=getattr(args, "distribution_sha256", None),
    )
    return {**distribution, "source_root": str(source)}


def _load_existing(root: Path, inventory: dict[str, Any] | None = None) -> dict[str, Any]:
    path = safe_metadata_join(root, INSTALL_MANIFEST_PATH)
    return load_manifest(path, inventory=inventory) if path.exists() else None


def run_installation_command(args: argparse.Namespace) -> int | None:
    if args.command == "distribution":
        if args.distribution_action == "build":
            report = build_distribution(
                args.root,
                args.output,
                args.version,
                args.source_commit,
            )
            _emit(report, args.json)
            return 0
        report = verify_distribution(
            args.root,
            version=args.version,
            source_commit=args.source_commit,
            expected_digest=args.distribution_sha256,
        )
        _emit(report, args.json)
        return 0

    if args.command == "install":
        root = Path(args.project_root).resolve(strict=True)
        distribution = _dist(args)
        existing = _load_existing(root)
        plan = plan_install(root, distribution, existing)
        if args.apply and (args.resume_journal or not plan["conflicts"]):
            report = apply_install(root, distribution["root"], distribution, existing, resume=args.resume_journal)
        else:
            report = plan
            report["outcome"] = "confirmed_failure" if plan["conflicts"] else "dry_run"
            report["writes_performed"] = False
        _emit(report, args.json)
        return 0 if report["outcome"] in {"confirmed_success", "dry_run"} else 2

    if args.command == "init":
        if args.dry_run and (args.apply or args.authorize_config):
            raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "--dry-run cannot be combined with write authorization", {})
        if args.apply != args.authorize_config:
            raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "actual init requires --apply and --authorize-config together", {})
        root = Path(args.project_root).resolve(strict=True)
        if args.template:
            report = init_template(root, args.config_path or ".devflow/config.template.json", apply=args.apply)
        else:
            if not args.lifecycle_authority or not args.classification_mode:
                raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "configured init requires lifecycle and classification authority", {})
            report = init_configured(
                root,
                repository=args.repository,
                integration_branch=args.integration_branch,
                lifecycle_authority=args.lifecycle_authority,
                classification_mode=args.classification_mode,
                risk_field=args.risk_field,
                config_path=args.config_path or ".devflow/config.json",
                apply=args.apply,
            )
        _emit(report, args.json)
        return 0

    if args.command == "doctor":
        root = Path(args.project_root).resolve(strict=True)
        report = doctor_local(root, baseline_path=args.baseline)
        if args.online:
            online = doctor_online(root, sample_issue=args.sample_issue)
            report["online"] = online
        _emit(report, args.json)
        return 0 if report.get("local_consistency") in {"valid", "missing"} else 2

    if args.command == "upgrade":
        root = Path(args.project_root).resolve(strict=True)
        prior_info = _read_prior(args, root)
        prior = prior_info["inventory"]
        old_manifest = _load_existing(root)
        if old_manifest is None:
            raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "installation manifest is missing", {})
        distribution = _dist(args)
        if args.apply and args.resume_journal:
            report = apply_upgrade(root, old_manifest, prior, distribution["root"], distribution, resume=True)
            report["baseline_scope"] = prior_info["baseline_scope"]
        else:
            plan = plan_upgrade(root, old_manifest, prior, distribution, baseline_scope=prior_info["baseline_scope"])
            if args.apply and not plan["conflicts"]:
                report = apply_upgrade(root, old_manifest, prior, distribution["root"], distribution)
                report["baseline_scope"] = prior_info["baseline_scope"]
            else:
                report = plan
                report["outcome"] = "confirmed_failure" if plan["conflicts"] else "dry_run"
                report["writes_performed"] = False
        _emit(report, args.json)
        return 0 if report["outcome"] in {"confirmed_success", "dry_run"} else 2

    if args.command == "uninstall":
        root = Path(args.project_root).resolve(strict=True)
        prior_info = _read_prior(args, root)
        prior = prior_info["inventory"]
        manifest = _load_existing(root, prior)
        if manifest is None:
            if args.resume_journal and not args.apply:
                report = {
                    "operation": "uninstall",
                    "outcome": "dry_run",
                    "writes_performed": False,
                    "journal": ".devflow/installation.pending.json",
                    "next_action": "--apply --resume-journal",
                }
                _emit(report, args.json)
                return 0
            if args.resume_journal:
                report = apply_uninstall_completed(root, prior)
                _emit(report, args.json)
                return 0 if report["outcome"] == "confirmed_success" else 2
            raise DevflowError(INSTALL_SOURCE_UNVERIFIED, "installation manifest is missing", {})
        plan = plan_uninstall(root, manifest, prior, baseline_scope=prior_info["baseline_scope"])
        if args.apply:
            report = apply_uninstall(root, manifest, prior, resume=args.resume_journal)
            report["baseline_scope"] = prior_info["baseline_scope"]
        else:
            report = {**plan, "outcome": "dry_run", "writes_performed": False}
        _emit(report, args.json)
        return 0 if report["outcome"] in {"confirmed_success", "dry_run", "partial", "partial_success"} else 2
    return None
