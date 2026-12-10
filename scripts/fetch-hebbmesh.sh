#!/bin/sh
# Fetch HebbMesh (configuration 4) into data/cache/hebbmesh/, pinned to v1.7.0.
# HebbMesh is AGPL-3.0, so its code is never committed here (ADR-0002): the
# eval only runs it, through tools/hebbmesh/retrieve.mjs. Needs Node >= 22.5.
set -eu
cd "$(dirname "$0")/.."

repo=https://github.com/victormunoz-sec/hebbmesh.git
commit=feaa86820f01459c9bcbb901e4905014291f1f17  # tag v1.7.0
dest=data/cache/hebbmesh

if [ "$(git -C "$dest" rev-parse HEAD 2>/dev/null || true)" = "$commit" ]; then
    echo "hebbmesh already at $commit"
    exit 0
fi
rm -rf "$dest"
git clone --quiet --depth 1 --branch v1.7.0 "$repo" "$dest"
actual=$(git -C "$dest" rev-parse HEAD)
if [ "$actual" != "$commit" ]; then
    echo "hebbmesh v1.7.0 is $actual, expected $commit: the tag moved" >&2
    rm -rf "$dest"
    exit 1
fi
echo "fetched hebbmesh $commit"
