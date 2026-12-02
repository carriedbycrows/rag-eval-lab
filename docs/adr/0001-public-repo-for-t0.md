# ADR-0001: Public GitHub repo for a T0 experiment

- **Status:** Accepted by Oskar, 2026-12-02.

## Context

The Foundation says a T0 experiment is never public. The deliverable of
rag-eval-lab is a public GitHub repo (learning and CV), so this is an exception
under the first rule.

## Options

1. Keep T0 and allow a public repo with limited contents (chosen).
2. Promote to T1: full lifecycle, roughly 2–3 extra hours out of a 15-hour budget.
3. Keep the repo private: misses the goal.

## Decision

Stay T0. The repo may be public as long as it only ever holds:

- code, docs and the eval set written for this experiment;
- public Arbetsmiljöverket regulations whose reuse terms allow it, noted in the README.

Never in the repo: secrets or tokens, employer or customer material, personal data.

## Consequences

- Anything pushed is effectively permanent, so check what goes into each commit.
- No users or running service, so there's no attack surface beyond the repo content.
- The Local-first starter kit is added (Oskar's choice), so the public repo gets CI, OSV-Scanner and Dependabot.
