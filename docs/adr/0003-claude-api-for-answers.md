# ADR-0003: Claude API (paid) for writing and grading answers

- **Status:** Accepted by Oskar, 2026-12-11 ("I have some claude dollars so
  let's go with paid API for now", choosing it over a local model).

## Context

Rows 0–4 measure only retrieval. To see what retrieval quality does to the
final answer, a model has to write answers from the retrieved paragraphs, and
those answers have to be graded. The README promised "no paid APIs"; a paid
service needs Oskar's approval.

## Options

1. Claude API through the official `anthropic` package (chosen): good Swedish,
   a few dollars per run, billed to Oskar's Claude Console organization.
2. A local model: free, but slower and weaker in Swedish.
3. Skip answers: the lab keeps measuring search only.

## Decision

- `uv run answer` calls Claude Opus 5.5 to answer each question from the top 5
  paragraphs, and again to grade each answer. Server-side refusal fallback is
  on, so a declined request is retried on another model in the same call.
- Credentials come from Oskar's own `ant auth login` (or `ANTHROPIC_API_KEY` in
  his shell). No key is ever in the repo, a log or a chat.
- Tests use a fake client: CI never calls the API or spends money.
- Every run prints its token usage and cost.

## Consequences

- `uv run eval` (rows 0–4) is unchanged and still free.
- Oskar sets a monthly spend limit on the Console organization before the first
  run. A run costs a few dollars; the hard ceiling is about $45 (every call
  hitting its 16,000-token output cap).
- Removable in one commit: `answer.py`, its tests, this ADR and the dependency.
