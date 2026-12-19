#!/bin/bash
# Re-runs every simulation used in the report (about 4 h on 4 cores). Geometry defaults are in geom.Params.
set -e
cd "$(dirname "$0")"
PY=${PY:-python}
FEED=41.6
STUB="--stub-dist 28.88 --stub-legs L:27.54,R:4"
run() { echo "=== $(date +%T) $*"; $PY "$@" 2>&1 | grep -E '^\{' ; }
run run_patch.py nominal_lid --lid --feed-len $FEED $STUB
for e in NW N NE E; do run run_array.py $e; done
run run_patch.py nominal_nolid --feed-len $FEED $STUB
run run_patch.py er42_lid --lid --er 4.2 --feed-len $FEED $STUB --no-ff
run run_patch.py er46_lid --lid --er 4.6 --feed-len $FEED $STUB --no-ff
run run_patch.py h14_lid --lid --h 1.44 --feed-len $FEED $STUB --no-ff
run run_patch.py h18_lid --lid --h 1.76 --feed-len $FEED $STUB --no-ff
run run_patch.py lider26 --lid --lid-er 2.6 --feed-len $FEED $STUB --no-ff
run run_patch.py lider30 --lid --lid-er 3.0 --feed-len $FEED $STUB --no-ff
run run_patch.py conv07_lid --lid --scale 0.7 --edge 0.3214 --feed-len $FEED $STUB
run run_patch.py conv05_lid --lid --scale 0.5 --edge 0.45 --feed-len $FEED $STUB --no-ff
for sc in 1.0 0.7 0.5; do run run_line.py h16_zg_s$sc --h 1.6 --w 1.48 --gw 3 --scale $sc; done
echo "=== done $(date +%T)"
