# Release checklist: <name> <version>

Stage 5 Verify. T2 completes all of it; T1 uses the items that apply.

## Code and tests
- [ ] CI green on the release tag, full suite
- [ ] End-to-end tests pass on staging
- [ ] No skipped tests, lowered thresholds or disabled rules

## Security
- [ ] Security scans clean (gitleaks, Semgrep, OSV-Scanner, zizmor)
- [ ] Threat model mitigations tested
- [ ] External security review done (before a Sensitive launch)

## Data and privacy
- [ ] Data table current; export and deletion work (T2)
- [ ] No personal data in logs

## Accessibility (T2, UIs used outside bramblestack)
- [ ] Manual pass: keyboard only, focus visible and never hidden, 200% zoom, reduced motion, one screen-reader pass on the main flows

## Robustness and operations
- [ ] 10x load smoke test passed on staging
- [ ] Restore drill passed
- [ ] Rollback ready; runbook current

## Atlassian items for Forge apps
- [ ] Marketplace security requirements and personal data reporting

## Go or no-go
Decision, by Oskar, on <date>.
