# Project card: rag-eval-lab

- **Pitch:** Measure how much retrieval quality improves, step by step (dense → hybrid → hybrid + reranker), on Swedish AFS regulations, and show it in one results table. A second, English dataset (LoCoMo-10) checks the same searches on conversations.
- **Family:** Local-first (Python + uv).
- **Tier:** T0 Experiment.
- **Sensitive flag:** No. Public regulations only; no employer or customer material, ever.
- **Stage:** 0 Idea → building (T0).
- **Why build it:** Learning and CV.
- **What to learn:** How much hybrid search and reranking add over dense-only retrieval on Swedish technical text, and how to build a trustworthy eval set.
- **Kill criteria:** More than ~15 hours spent; or the corpus can't be reused publicly.
- **T0 expiry date:** 2026-12-16 (two weeks from start).
- **Exceptions:** Public repo allowed under ADR-0001. Node runtime and AGPL HebbMesh (fetched, never committed) for configuration 4 under ADR-0002. Paid Claude API for writing and grading answers under ADR-0003. LoCoMo-10 (CC BY-NC 4.0, fetched, never committed) under ADR-0004.
- **Kit:** Local-first starter kit added (Oskar's choice, 2026-12-02).
- **Corpus:** 3–4 AFS 2023:x regulations; one § per chunk, ID like `afs-2023-1:kap2:7§`.
