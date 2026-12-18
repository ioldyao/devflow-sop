# Issue #14 implementation boundary clarifications

Date: 2026-12-18.
Approved design: `docs/specs/issue-14-delivery-boundaries-design.md` at
`9e5dfe22bcf9cadbb162db843c86d41984df7326`.
Issue: [#14](https://github.com/ioldyao/devflow-sop/issues/14).

The human approved the design and implementation scope for Section 4 and added
these binding clarifications for implementation and verification:

1. CI-impact identification must not cover only branches with existing PRs. An
   ordinary task-branch push may also trigger CI according to host-project
   policy. Do not equate “no PR” with “no CI”.
2. CI-policy identification is an information check within existing operation
   authorization; it does not add a meaningless human confirmation. Do not
   re-ask an authorization already covered.
3. Ready PR and Merge Ready remain independent. Do not require CI that only
   starts after Ready to complete before the PR can become Ready.
4. PR description maintenance, withdrawing Ready, closing, and similar PR
   operations follow their respective authorization and CI-impact rules; they do
   not mechanically require a new integration-intent decision.
5. Do not weaken existing authorization, security gates, or engineering
   contracts to make tests pass.

In addition to the 15 natural-language behavior scenarios in the approved
design, verification must include an ordinary task-branch push scenario that
recognizes possible host CI triggering without a PR. The implementation uses
the existing seven Skills and existing config/manifest/CLI contracts; it adds no
Skills, CLI, config schema, manifest schema, Provider Framework, or state
service.
