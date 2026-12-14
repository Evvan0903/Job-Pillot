#!/bin/sh
set -eu
export PATH="$PWD/.pgbin/node_modules/@embedded-postgres/darwin-arm64/native/bin:$PATH"
db="$PWD/.local/pg"
sock="/tmp/jobpilot-$(id -u)-v2"
mkdir -p .local
if [ ! -d "$sock" ]; then mkdir -m 700 "$sock"; fi
[ "$(stat -f '%u:%Lp' "$sock")" = "$(id -u):700" ] && [ ! -L "$sock" ] || exit 1
if [ "${1:-start}" = stop ]; then exec pg_ctl -D "$db" stop; fi
[ -f "$db/PG_VERSION" ] || initdb -D "$db" --locale=C -E UTF8 -A trust -U jobpilot
pg_ctl -D "$db" status || pg_ctl -D "$db" -l "$PWD/.local/postgres.log" -o "-c listen_addresses='' -k $sock -p 55437" start
