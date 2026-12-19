#!/bin/bash
# Mesh convergence: GCPW thru line and the nominal patch at three mesh scales.
cd "$(dirname "$0")"
run() { echo "=== $(date +%T) $*"; python "$@" 2>&1 | grep -E '^\{' ; }
for sc in 1.0 0.7 0.5; do run run_line.py h16_s$sc --h 1.6 --w 1.48 --gw 3 --scale $sc; done
run run_patch.py conv05_lid --lid --scale 0.5 --feed-len 41.6 --stub-dist 30.37 --stub-legs L:28.55,R:4
echo "=== done $(date +%T)"
