# Test plan: <name>

Stage 3 Test spec. The gate passes when every criterion has a red test and the test names read as a spec. Tests written first are strict expected failures that wait at most about 2 seconds.

## Each criterion and security requirement mapped to named tests

| Criterion or requirement | Test file | What the tests prove |
| --- | --- | --- |
| AC-1 | | |

## Tenant isolation
Multi-customer products: tenant B can't read tenant A's data.

## Object ownership
More than one user: user B gets 404 on user A's object in the same tenant.

## Roles
More than one role: a non-admin gets 403 on an admin route.

## Authentication

## Invalid input

## Webhook tests
Signature checked, duplicates ignored, failures kept for replay.

## Accessibility scans for T2 UIs
`@axe-core/playwright`, one test per key page and state, failing on any violation tagged `wcag2a`, `wcag2aa`, `wcag21aa` or `wcag22aa`. T0 and T1 skip WCAG tests: write "Not applicable (T0 or T1)".

## Load and restore checks
The 10x load smoke test and the restore drill (Verify).

## Not covered by automated tests
What is checked by hand, and when.
