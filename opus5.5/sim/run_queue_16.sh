#!/bin/bash
# 1.6 mm board with the same stub technique (answers "can 1.6 mm FR4 meet the spec?")
set -e
cd "$(dirname "$0")"
run() { echo "=== $(date +%T) $*"; python "$@" 2>&1 | grep -E '^\{' ; }
# baseline: inset patch with lid, short feed, for the circuit fit
run run_patch.py h16_base_lid --lid --h 1.6 --w 1.48 --L 28.4 --y0 11.2 --feed-len 6 --no-ff
