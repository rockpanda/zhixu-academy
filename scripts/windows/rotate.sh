set -eu
pw=$(cat /run/secrets/postgres)
test -n "$pw"
printf '%s\n%s\n' "$pw" "$pw" | psql -X -U zhixu -d zhixu -v ON_ERROR_STOP=1 -c '\password zhixu'
PGPASSWORD="$pw" psql -X -h 127.0.0.1 -U zhixu -d zhixu -v ON_ERROR_STOP=1 -c 'SELECT 1' >/dev/null
