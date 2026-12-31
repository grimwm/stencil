#!/bin/sh
# Lint the HTML under a directory (default /workspace). Exits 1 for a violation, 0 for a pass.
target="${1:-/workspace}"
cd "$target" || exit 1

if ! find . -name '*.html' -type f | grep -q .; then
  echo "No HTML files found to lint"
  exit 0
fi

# A .json name: html-validate picks how to load its config by the extension.
scratch=$(mktemp -d)
config="$scratch/htmlvalidate.json"
# "root": a .htmlvalidate.json in the submission must not merge over these rules.
echo '{"root":true,"extends":["html-validate:standard"],"rules":{"void-style":["error",{"style":"omit"}],"no-trailing-whitespace":"error","attr-quotes":["error",{"unquoted":false}],"attribute-allowed-values":"off"}}' > "$config"
# Lint a copy holding the HTML files alone, so a submission's ignore file or
# config cannot hide a page from the rules.
copy="$scratch/work"
mkdir "$copy" || exit 125
find . -name '*.html' -type f -exec sh -c \
  'for f; do mkdir -p "$0/${f%/*}" && cp "$f" "$0/$f" || exit 1; done' "$copy" {} + || exit 125
cd "$copy" || exit 125
html-validate --config "$config" "**/*.html" >"$scratch/out" 2>&1
status=$?
sed "s#$copy/##" "$scratch/out" # report the paths as the author knows them
cd /
rm -rf "$scratch"
# 125 tells QED the check could not run, rather than that the work failed it.
case "$status" in
  0 | 1) exit "$status" ;;
  *) exit 125 ;;
esac
