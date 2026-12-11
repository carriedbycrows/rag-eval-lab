#!/bin/sh
# Fetch the LoCoMo-10 dataset into data/cache/locomo/, pinned to a commit and a
# checksum. LoCoMo is CC BY-NC 4.0, so it is never committed here (ADR-0004).
set -eu
cd "$(dirname "$0")/.."

commit=3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376  # snap-research/locomo main, 2024-08-13
sha256=79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4
url=https://raw.githubusercontent.com/snap-research/locomo/$commit/data/locomo10.json
dest=data/cache/locomo/locomo10.json

if [ -f "$dest" ] && [ "$(shasum -a 256 "$dest" | cut -d' ' -f1)" = "$sha256" ]; then
    echo "locomo10.json already fetched"
    exit 0
fi
mkdir -p "$(dirname "$dest")"
curl -sSfL -o "$dest.part" "$url"
actual=$(shasum -a 256 "$dest.part" | cut -d' ' -f1)
if [ "$actual" != "$sha256" ]; then
    echo "locomo10.json has sha256 $actual, expected $sha256" >&2
    rm -f "$dest.part"
    exit 1
fi
mv "$dest.part" "$dest"
echo "fetched locomo10.json ($commit)"
