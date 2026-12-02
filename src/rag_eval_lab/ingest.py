"""Turn AFS regulation pages from av.se into one chunk per paragraph (§).

Reads data/raw/<doc>.html (fetched by scripts/download-corpus.sh) and writes
data/chunks.jsonl. Only the binding rules block is kept: the preamble,
transitional provisions and appendices are skipped, because appendices can
quote copyrighted standards (AFS 2023:12 bilaga 1 quotes SIS text).
"""

import json
import re
from html.parser import HTMLParser
from pathlib import Path

DOCS = ["afs-2023-1", "afs-2023-2", "afs-2023-3", "afs-2023-12"]
BASE_URL = (
    "https://www.av.se/arbetsmiljoarbete-och-inspektioner/publikationer/foreskrifter/"
)
RAW_DIR = Path("data/raw")
CHUNKS_PATH = Path("data/chunks.jsonl")
INDEX_PATH = Path("data/chunk-index.md")

VOID_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "source",
    "wbr",
}
# Buttons are UI labels; figures hold copyrighted illustrations. Tables are kept:
# on av.se they sit only inside the popup dialog markup.
SKIP_TAGS = {"button", "figure", "script", "style"}
SKIP_CLASSES = {"provisioncmsurl"}  # "Stöd och verktyg" links to the website
HEADING_TAGS = {"h2", "h3", "h4", "h5", "h6"}
BLOCK_TAGS = {"p", "li", "div", "tr", "table", "ol", "ul"}

CHAPTER_RE = re.compile(r"^(\d+)\s*kap\.")
SECTION_RE = re.compile(r"^(\d+)\s*([a-z]?)\s*§$")


def doc_url(doc: str) -> str:
    _, year, number = doc.split("-")
    return f"{BASE_URL}afs-{year}{number}/"


def doc_label(doc: str) -> str:
    _, year, number = doc.split("-")
    return f"AFS {year}:{number}"


def clean(text: str) -> str:
    lines = (" ".join(line.replace("\xa0", " ").split()) for line in text.splitlines())
    return "\n".join(line for line in lines if line)


class _Parser(HTMLParser):
    def __init__(self, doc: str) -> None:
        super().__init__(convert_charrefs=True)
        self.doc = doc
        self.stack: list[tuple[str, bool, bool]] = []  # (tag, skip, is_rules)
        self.chapter: int | None = None
        self.heading = ""
        self.capture: list[str] | None = None  # heading or section-sign text being read
        self.capture_kind = ""
        self.anchor = ""
        self.chunks: list[dict] = []
        self.body: list[str] = []

    def _inside(self, index: int) -> bool:
        return any(entry[index] for entry in self.stack)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in VOID_TAGS:
            if tag == "br":
                self.handle_data("\n")
            return
        a = dict(attrs)
        classes = set((a.get("class") or "").split())
        skip = tag in SKIP_TAGS or bool(classes & SKIP_CLASSES)
        self.stack.append((tag, skip, "rules" in classes))
        if not self._inside(2) or self._inside(1):
            return
        if tag in HEADING_TAGS:
            self.capture, self.capture_kind = [], "heading"
        elif tag == "span" and "section-sign" in classes:
            self.capture, self.capture_kind = [], "section"
            self.anchor = a.get("id") or ""

    def handle_endtag(self, tag: str) -> None:
        if tag not in (entry[0] for entry in self.stack):
            return
        in_rules = self._inside(2) and not self._inside(1)
        while self.stack.pop()[0] != tag:
            pass
        if not in_rules:
            return
        if self.capture is not None and (tag in HEADING_TAGS or tag == "span"):
            self._end_capture()
        elif tag in BLOCK_TAGS:
            self.body.append("\n")
        elif tag == "td":
            self.body.append(" ")

    def handle_data(self, data: str) -> None:
        if not self._inside(2) or self._inside(1):
            return
        if self.capture is not None:
            self.capture.append(data)
        elif self.chunks:
            self.body.append(data)

    def _end_capture(self) -> None:
        text = clean("".join(self.capture or []))
        kind, self.capture = self.capture_kind, None
        if kind == "heading":
            self.heading = text
            match = CHAPTER_RE.match(text)
            if match:
                self.chapter = int(match.group(1))
        else:
            self._start_chunk(text)

    def _start_chunk(self, sign: str) -> None:
        match = SECTION_RE.match(sign)
        if not match:
            raise ValueError(f"{self.doc}: unexpected section sign {sign!r}")
        self._flush()
        section = match.group(1) + match.group(2)
        chapter = f"kap{self.chapter}:" if self.chapter is not None else ""
        cited = f"{self.chapter} kap. " if self.chapter is not None else ""
        self.chunks.append(
            {
                "id": f"{self.doc}:{chapter}{section}§",
                "doc": self.doc,
                "chapter": self.chapter,
                "section": section,
                "heading": self.heading,
                "url": doc_url(self.doc) + (f"#{self.anchor}" if self.anchor else ""),
                "text": f"{doc_label(self.doc)}, {cited}{sign}. {self.heading}\n",
            }
        )

    def _flush(self) -> None:
        if self.chunks:
            self.chunks[-1]["text"] = clean(
                self.chunks[-1]["text"] + "".join(self.body)
            )
        self.body = []


def parse_chunks(doc: str, html: str) -> list[dict]:
    parser = _Parser(doc)
    parser.feed(html)
    parser.close()
    parser._flush()
    if not parser.chunks:
        raise ValueError(f"{doc}: no paragraphs found; is this an AFS regulation page?")
    ids = [c["id"] for c in parser.chunks]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        raise ValueError(f"{doc}: duplicate chunk ids {duplicates}")
    return parser.chunks


def main() -> None:
    chunks = []
    for doc in DOCS:
        path = RAW_DIR / f"{doc}.html"
        if not path.exists():
            raise SystemExit(f"{path} is missing: run scripts/download-corpus.sh first")
        doc_chunks = parse_chunks(doc, path.read_text(encoding="utf-8"))
        print(f"{doc}: {len(doc_chunks)} chunks")
        chunks += doc_chunks
    with CHUNKS_PATH.open("w", encoding="utf-8") as f:
        for chunk in chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")
    print(f"wrote {len(chunks)} chunks to {CHUNKS_PATH}")
    INDEX_PATH.write_text(index_markdown(chunks), encoding="utf-8")
    print(f"wrote a readable index to {INDEX_PATH}")


def index_markdown(chunks: list[dict]) -> str:
    """One line per chunk, for writing and checking eval questions by eye."""
    lines = ["# Chunk index", "", "Generated by `uv run ingest`. Do not edit.", ""]
    for chunk in chunks:
        first_line = chunk["text"].split("\n")[1] if "\n" in chunk["text"] else ""
        lines.append(f"- `{chunk['id']}` **{chunk['heading']}**: {first_line[:90]}")
    return "\n".join(lines) + "\n"
