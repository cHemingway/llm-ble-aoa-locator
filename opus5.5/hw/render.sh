#!/bin/bash
# Render the board (top copper + edges) to PNG for review: render.sh OUT.png [dpi]
set -e
cd "$(dirname "$0")"
T=$(mktemp -d)
kicad-cli pcb export pdf --layers F.Cu,Edge.Cuts,F.Fab --mode-single -o "$T/top.pdf" aoa.kicad_pcb >/dev/null
pdftoppm -r "${2:-60}" -png -singlefile "$T/top.pdf" "${1%.png}"
rm -rf "$T"
