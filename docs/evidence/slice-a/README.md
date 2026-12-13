# Slice A read-only evidence

These files were produced by running the Slice A CLI against
`ioldyao/devflow-sop` with the existing authorized `gh` credential.

- Commands, revision, environment, and exit codes: `commands.log`.
- `config-validate.json`: project config validation result.
- `identity.json`: target repository, remotes, and ID validation.
- `capabilities.json`: native capability states, pagination completeness, and permission evidence.
- `status-project.json`: bounded project overview.
- `status.json`: Issue #2 read-only status and separated facts.
- `status-no-policy.json`: raw-facts mode with no project policy.
- `audit.json`: Issue #2 Issue Contract structure and multilingual duplicate search.

All calls were read-only: REST GET or GraphQL query. No mutation, issue
create/update, label setup, Projects write, or write-based permission probe was
performed. The evidence contains no token values. This evidence was captured
after the J1–J6 final review fixes against implementation revision
`d6b8b3ff39d45d0369faf12736761054df4d9cf5`.

The audit output includes the public Issue #2 body because the audit command reads
it as untrusted text. It is not executed.

Mock/local unit tests are separate from this real read-only evidence. These
results are partial Axx coverage, not a full acceptance pass.
