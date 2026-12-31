#!/bin/sh
# Lint the JavaScript under /workspace. Exits 1 for a violation, 0 for a pass,
# 125 when ESLint itself could not run (QED reads that as "could not check").
cd "${1:-/workspace}" || exit 1
if ! find . -name node_modules -prune -o -type f \( -name '*.js' -o -name '*.mjs' -o -name '*.cjs' \) -print | grep -q .; then
  echo "No JavaScript files found to lint"
  exit 0
fi
# --config lives outside the submission, so a student's own config is ignored.
/lint/node_modules/.bin/eslint --config /lint/eslint.config.mjs .
rc=$?
case "$rc" in
  0 | 1) exit "$rc" ;;
  *) exit 125 ;;
esac
