#!/bin/sh
# Lint the Python under /workspace. Exits 1 for a violation, 0 for a pass, 125
# when ruff itself could not run (QED reads that as "could not check").
cd "${1:-/workspace}" || exit 1
if ! find . -name '*.py' -type f | grep -q .; then
  echo "No Python files found to lint"
  exit 0
fi
# --isolated: a configuration file in the submission cannot switch rules off.
# --no-respect-gitignore: nor can a .gitignore or .ignore hide files from it.
ruff check --isolated --no-cache --no-respect-gitignore --select E,F,W,B .
rc=$?
case "$rc" in
  0 | 1) exit "$rc" ;;
  *) exit 125 ;;
esac
