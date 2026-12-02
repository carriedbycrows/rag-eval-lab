---
name: web-design-guidelines
description: Review UI code for Web Interface Guidelines compliance. Use when asked to "review my UI", "check accessibility", "audit design", "review UX", or "check my site against best practices", and when the reviewer checks changed UI files.
metadata:
  author: vercel (vendored by bramblestack)
  version: "1.0.0-bramblestack.1"
  argument-hint: <file-or-pattern>
---

# Web Interface Guidelines

Review files for compliance with the Web Interface Guidelines.

## How it works

1. Read the rules from `rules.md` in this skill's folder. Never fetch them from the web.
2. Read the specified files (or ask which files to review).
3. Check them against every rule in `rules.md`.
4. Output findings in the terse `file:line` format that `rules.md` specifies.

## bramblestack scope

- Accessibility, focus, forms and anti-pattern findings are review findings to fix.
- Copy and typography house style (Title Case, curly quotes, "&") is advice, not a gate.
- A rule that suggests adding a library (for example nuqs or virtua) does not override the dependency rule: flag it, don't add it.
- The automated WCAG check is the axe test in the end-to-end suite; this review complements it and never replaces it.

## Provenance

Rules copied from vercel-labs/web-interface-guidelines at commit 434b7f91364665f2f733b310ec54809bf8f37937 (2026-10-05), MIT licence. Update only on purpose: diff the new rules.md, read it, then bump the version above.
