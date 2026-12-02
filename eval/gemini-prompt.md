# Prompt used to draft eval/questions.jsonl with Gemini

Attach `data/chunks.jsonl` to the conversation, then paste everything below the line.

---

You are helping build an evaluation set for a retrieval experiment on Swedish
work-environment regulations. The attached file `chunks.jsonl` has one JSON
object per line. Each object is one paragraph (§) of an AFS regulation, with
an `id` (for example `afs-2023-12:kap3:49§`), a `heading` and the full `text`.

Write **30 questions in Swedish** that a retrieval system should answer by
finding the right chunk(s).

## Output format

Output only JSON Lines: one JSON object per line. No prose, no code fences, no
commas between lines, no surrounding brackets. Each object has these fields:

```
{"id": "q01", "question": "...", "expected": ["<chunk id>"], "kind": "exact", "evidence": "..."}
```

- `id`: `q01` to `q30`.
- `question`: the question in Swedish.
- `expected`: the chunk id(s) that answer the question, copied character for
  character from the `id` field in the file, including the `§`. Never invent
  or retype an id.
- `kind`: `exact` or `paraphrase` (see below).
- `evidence`: a short quote from the expected chunk, at most 15 words, that
  shows it answers the question.

## The mix

- **12 `exact` questions** that use the regulation's own terms:
  - 6 that cite a paragraph by number, as a person would write it, for
    example "Vad kräver 2 kap. 5 § i AFS 2023:3?" or "Vad står det i
    AFS 2023:1 7 §?". Vary the phrasing.
  - 6 about a defined term from a "Definitioner" paragraph, for example
    "Vad menas med arbetsanpassning?". Use the term exactly as defined.
- **18 `paraphrase` questions** that ask about the content in the everyday
  words of a manager, safety representative or employee, without naming
  the regulation or the § number.
  - Do not reuse the distinctive words of the chunk or its heading. Use
    synonyms and describe the situation instead. For example, ask "Hur
    varmt får det vara på ett kontor?" rather than repeating the chunk's
    wording about "termiskt klimat".
  - At most a few short common words (such as arbetsgivare, arbetstagare)
    may overlap with the chunk text.

## Spread across the corpus

- `afs-2023-1`: 3 questions
- `afs-2023-2`: 8 questions
- `afs-2023-3`: 9 questions
- `afs-2023-12`: 10 questions

Spread the questions across different chapters. Don't ask two questions about
the same paragraph.

## Make every question unambiguous

- A question must be answerable from the expected chunk(s) alone.
- If two or three chunks together are needed, or each fully answers the
  question, list all of them in `expected`. Include 3–5 such questions.
- If more than three chunks could reasonably answer it, the question is too
  broad: replace it with a more specific one.
- Avoid questions whose answer is mostly in an "Allmänna råd" passage that
  repeats across many paragraphs.

Before you output, check each line: is every `expected` id present in the
file exactly as written, and would a careful reader agree that no other
chunk answers the question better? Fix or replace any line that fails.
