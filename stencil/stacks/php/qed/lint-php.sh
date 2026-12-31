#!/bin/sh
# Lint the PHP under a directory (default /workspace). Exits 1 for a violation,
# 0 for a pass. It never exits 125, 126 or 127: QED reads those as "could not
# run", not "failed". The optional argument exists so the check script can run
# this without a container.
target="${1:-/workspace}"
cd "$target" || exit 1

if ! find . -name '*.php' -type f | grep -q .; then
  echo "No PHP files found to lint"
  exit 0
fi

status=0
find . -name '*.php' -type f -print0 | xargs -0 -n1 php -l || status=1
php "${PHPCS_PHAR:-/usr/local/bin/phpcs.phar}" --no-colors --standard=PSR12 \
  --exclude=PSR1.Files.SideEffects --extensions=php . || status=1
exit "$status"
