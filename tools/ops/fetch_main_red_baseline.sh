#!/usr/bin/env bash
# Fetch the authoritative main baseline; never substitute candidate contents.
set -eu
out=${1:?usage: fetch_main_red_baseline.sh OUTPUT}
tmp=$(mktemp "${out}.XXXXXX")
trap 'rm -f -- "$tmp"' EXIT
if ! git fetch --depth=1 origin main; then
    echo '[ratchet] HOLD: cannot fetch origin main' >&2
    exit 2
fi
if ! git show FETCH_HEAD:tools/ops/red_baseline.json > "$tmp" || [[ ! -s "$tmp" ]]; then
    echo '[ratchet] HOLD: main baseline missing or empty' >&2
    exit 2
fi
mv -- "$tmp" "$out"
