#!/bin/sh
set -eu
cd "$(dirname "$0")"
export JP_SOCKET="${JP_SOCKET:-/tmp/jobpilot-$(id -u)-v2}"
export DBT_SEND_ANONYMOUS_USAGE_STATS=false
unset PYTHONPATH
dbt build --profiles-dir .
cp target/run_results.json ../../out/v22/dbt_first.json
dbt build --profiles-dir .
cp target/run_results.json ../../out/v22/dbt_replay.json
dbt docs generate --static --profiles-dir .
