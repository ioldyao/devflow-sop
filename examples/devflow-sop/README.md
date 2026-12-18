# Example project configurations

- `config.json` — native status + native risk field example. Native Fields risk
  writes are implemented and locally tested, but **not live-platform verified**
  (D10 blocked because the test account had no Issue Field definitions).
- `config-risk-labels.json` — native status + risk labels. This is the
  D10-real-platform-verified risk combination.

The examples are illustrative. They do not migrate an existing project policy.
Do not create account-level Issue Fields without separate authorization.

Project CI trigger/resource policy is documented in the host project's rules,
docs, and CI workflow files and read read-only by DevFlow SOP; it is not a new
field in these example configs. See `docs/installation.md` ("Project CI policy")
for the current docs-first rule.
