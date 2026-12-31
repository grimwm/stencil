#!/usr/bin/env bash
# Render docs/diagrams/*.d2 to the SVGs committed beside them.
# GitHub does not render D2, so the SVG is what the docs embed.
#
#   scripts/render_diagrams.sh           render every diagram
#   scripts/render_diagrams.sh --check   fail if a committed SVG is stale
#
# The d2 version is pinned: another version lays out differently, which would
# make --check fail for a diagram nobody touched. D2 names the binary to run.
set -euo pipefail

version=v0.12.0
d2=${D2:-d2}
root=$(cd "$(dirname "$0")/.." && pwd)

found=$("$d2" --version)
if [[ "${found#v}" != "${version#v}" ]]; then
  echo "render_diagrams: need d2 $version, found $found" >&2
  exit 1
fi

mode=${1:-render}
if [[ "$mode" != render && "$mode" != --check ]]; then
  echo "usage: render_diagrams.sh [--check]" >&2
  exit 2
fi

scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT

stale=0
for source in "$root"/docs/diagrams/*.d2; do
  svg=${source%.d2}.svg
  out="$scratch/$(basename "$svg")"
  "$d2" --layout=dagre --theme=0 --pad=20 "$source" "$out" >/dev/null 2>&1 ||
    { echo "render_diagrams: d2 failed on $source" >&2; exit 1; }
  if [[ "$mode" == --check ]]; then
    if ! cmp -s "$out" "$svg"; then
      echo "stale: ${svg#"$root"/} (run scripts/render_diagrams.sh)" >&2
      stale=1
    fi
  else
    cp -f "$out" "$svg"
    echo "rendered ${svg#"$root"/}"
  fi
done
exit "$stale"
