# Provenance

source: https://github.com/semgrep/semgrep-rules
commit: a84ff9cc2453ca91d581380de4b8b3f272f6f4be
modified: no (files are unchanged; one file left out, see below)

Copied at the commit above (2026-09-22), rule `.yaml` files only, never their test targets (which hold fake secrets):

- `python/lang/security/`: every rule, `audit/` included.
- `generic/secrets/security/`: every rule except `detected-slack-webhook.yaml`, whose example URL gitleaks reports as a leak. gitleaks already checks Slack webhooks.

Licence: Semgrep Rules License v1.0 (`LICENSE`): internal use is allowed, it isn't open source. Oskar approved vendoring under it (D4, 6 Oct 2026).

`.semgrepignore` at the repo root keeps Semgrep from scanning these files, which hold the patterns they look for.

Update only on purpose: copy the same folders at a new commit, diff them, read the changed rules, run the pre-push hook, then change the commit above.
