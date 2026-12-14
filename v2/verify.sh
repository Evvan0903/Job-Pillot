#!/bin/sh
set -eu
python -m v2.analyze
python -m unittest -v v2.test_db v2.ml_tests v2.dashboard_test
