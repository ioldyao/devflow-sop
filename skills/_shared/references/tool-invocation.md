# Tool invocation

Use one tool contract in every Skill. Do not maintain a second set of Skills for a different layout.

## Resolution order

1. **Installed project:** use the project-local launcher:

   ```bash
   python3 .devflow/bin/devflow.py <command>
   ```

   The launcher locates its package at `.devflow/kit/devflow/` relative to its own path and uses the project root that contains `.devflow/`. It does not need `PYTHONPATH`, a virtual environment, or a global installation. From a nested directory, give the launcher path explicitly (for example `../.devflow/bin/devflow.py`) or use `--project-root <project>`.

2. **Canonical devflow-sop source checkout:** use the source module from the source root:

   ```bash
   python3 -m devflow <command>
   ```

   When running from another directory, use an explicit source path or `--repo-root`; do not set a permanent `PYTHONPATH`.

3. **Neither available:** stop and report `TOOL_UNAVAILABLE`. Do not install packages, change global configuration, guess a project root, or invent a command.

## Rules

- `--project-root` / `--repo-root` supplied by the user takes precedence over any inferred root.
- The launcher derives the target project from its own installed location, not from the current working directory. Do not scan home, sibling, or arbitrary directories.
- Installed projects must not depend on the source checkout used to install them.
- Read-only commands (for example `doctor`) must not create project caches or modify the target.
- Examples in the Skills show the installed-project form. In the canonical source repository, substitute `python3 -m devflow`; the command arguments and semantics are unchanged.
