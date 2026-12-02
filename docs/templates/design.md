# Design: <name>

Stage 2 Design. The gate passes when every threat is mitigated or accepted, a separate reviewer passes it, and Oskar approves the summary. T1 keeps it to about a page.

## Five-sentence summary for approval
Plain language, five sentences or fewer.

## Diagram for Oskar
One Mermaid diagram of the modules and the main tables.

## What we store
In plain language, for Oskar.

| What we store | About whom | Why | For how long |
| --- | --- | --- | --- |
| | | | |

## Use-case table
One row per acceptance criterion. Nothing is designed that no row needs.

| Criterion | Action | Actor | Data read and written | Query it needs |
| --- | --- | --- | --- | --- |
| AC-1 | | | | |

## Context diagram
Who and what it talks to.

## Containers
Each deployable or runnable part, and what calls what. Inside it, modules grouped by what changes together.

## Data model
Entities with their owner, states and invariants, then the schema as DDL. For each personal-data column: its class, purpose and retention, and how deletion reaches it.

## Key flows

## Failure modes
A row for every external call, with its timeout.

| Failure | Handling |
| --- | --- |
| | |

## Tests the design needs
Tenant isolation, and the object-ownership (404) and role (403) tests where they apply.

## Loads and limits
Launch, 10x and 100x loads (10x must work without changes), and the platform limits that apply.

## Cost at 10x

## Recovery point and time

## Observability
Logs, error tracking, health check, alerts.

## Alternatives
Options considered, and why they were rejected.

## Review
Reviewer, date, verdict and findings, revision by revision.
