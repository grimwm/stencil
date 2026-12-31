#!/bin/sh
# Collect directory-index filenames under the docroot so nginx will serve
# Index.html (and any other case spelling of index.html / index.php / index.htm)
# on a case-sensitive filesystem. Then start nginx the way the image does.
set -eu

docroot=/var/www/html
out=/etc/nginx/case-index.conf
names="index.php index.html index.htm"
tmp=$(mktemp)

find "$docroot" -type f -exec basename {} \; >"$tmp" 2>/dev/null || true

while IFS= read -r base; do
  [ -n "$base" ] || continue
  lower=$(printf '%s' "$base" | tr '[:upper:]' '[:lower:]')
  case "$lower" in
    index.php|index.html|index.htm) ;;
    *) continue ;;
  esac
  case " $names " in
    *" $base "*) continue ;;
  esac
  names="$names $base"
done <"$tmp"
rm -f "$tmp"

printf 'index %s;\n' "$names" >"$out"

# Empty directory, so `autoindex` of / offers phpMyAdmin next to the real
# folders. Created here rather than in the tree: the proxy location owns
# the URL, and git does not track an empty directory.
if [ "${NGINX_PMA_INDEX:-}" = 1 ]; then
  mkdir -p "$docroot/phpMyAdmin"
fi

exec /docker-entrypoint.sh nginx -g 'daemon off;'
