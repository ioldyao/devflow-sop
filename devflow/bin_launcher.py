"""Project-local devflow launcher, generated into a distribution."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Prevent bytecode artifacts in the target project.
sys.dont_write_bytecode = True


def main() -> int:
    launcher = Path(__file__).resolve(strict=True)
    if launcher.name != "devflow.py" or launcher.parent.name != "bin" or launcher.parent.parent.name != ".devflow":
        print("TOOL_UNAVAILABLE: launcher is not in the expected project-local path", file=sys.stderr)
        return 2
    project_root = launcher.parent.parent.parent
    package_root = launcher.parent.parent / "kit"
    package = package_root / "devflow"
    if not package.is_dir() or not (package / "__main__.py").is_file():
        print("TOOL_UNAVAILABLE: installed devflow package is missing", file=sys.stderr)
        return 2
    sys.path.insert(0, str(package_root))
    # Set a project-relative default for the existing CLI without discarding
    # explicit repository-root or config arguments.
    command = next((arg for arg in sys.argv[1:] if not arg.startswith("-")), None)
    if command in {"install", "init", "doctor", "upgrade", "uninstall"}:
        if "--project-root" not in sys.argv[1:]:
            sys.argv.extend(["--project-root", str(project_root)])
    elif command == "distribution":
        pass
    elif command is not None:
        if "--repo-root" not in sys.argv[1:]:
            sys.argv.extend(["--repo-root", str(project_root)])
        if "--config" not in sys.argv[1:]:
            sys.argv.extend(["--config", str(project_root / ".devflow" / "config.json")])
    from devflow.__main__ import _run

    return _run()


if __name__ == "__main__":
    raise SystemExit(main())
