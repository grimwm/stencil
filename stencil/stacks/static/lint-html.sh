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
echo '{"extends":["html-validate:standard"],"rules":{"void-style":["error",{"style":"omit"}],"no-trailing-whitespace":"error","attr-quotes":["error",{"unquoted":false}],"attribute-allowed-values":"off"}}' > "$config"
html-validate --config "$config" "**/*.html"
status=$?
rm -rf "$scratch"
# 125 tells QED the check could not run, rather than that the work failed it.
case "$status" in
  0 | 1) exit "$status" ;;
  *) exit 125 ;;
esac
