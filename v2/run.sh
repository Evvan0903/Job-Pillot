#!/bin/sh
set -eu
export PYTHONPATH=".:${PYTHONPATH:-}"
if [ -f out/ml_human.csv ]; then
    echo 'Archive the existing out directory before starting a new review cohort.' >&2
    exit 1
fi
if [ -z "${1:-}" ]; then
    python -m v2.collect
    set -- "$(ls -dt out/raw/*/ | head -1)"
fi
python -m v2.prepare "$1"
python -m v2.db
python -m v2.ml
python -m v2.depth
python -m v2.eda
sh v2/verify.sh
