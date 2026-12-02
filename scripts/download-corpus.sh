#!/bin/sh
# Download the AFS regulation pages that make up the corpus into data/raw/.
# The regulation text is free of copyright (av.se, "Om webbplatsen"), but these
# pages also hold copyrighted illustrations, so data/raw/ is never committed:
# `uv run ingest` extracts the text into data/chunks.jsonl, which is.
# The committed chunks are the reference; av.se may have changed the pages since.
set -eu
cd "$(dirname "$0")/.."

base=https://www.av.se/arbetsmiljoarbete-och-inspektioner/publikationer/foreskrifter
mkdir -p data/raw
for doc in afs-2023-1 afs-2023-2 afs-2023-3 afs-2023-12; do
    slug=$(echo "$doc" | sed 's/^afs-\([0-9]*\)-\([0-9]*\)$/afs-\1\2/')
    # Write to a temp file first so a failed download never leaves a half page behind.
    curl -fsSL --proto '=https' --proto-redir '=https' \
        --connect-timeout 10 --max-time 60 --retry 2 \
        -o "data/raw/$doc.html.part" "$base/$slug/"
    mv "data/raw/$doc.html.part" "data/raw/$doc.html"
    echo "downloaded $doc"
done
date -u +%Y-%m-%d > data/raw/DOWNLOADED_ON
