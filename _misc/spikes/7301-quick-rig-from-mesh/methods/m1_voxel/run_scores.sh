#!/bin/bash
# usage: run_scores.sh [outdir] [tag]  -> <outdir>/scores<tag>.json (system python, ../../meshes/score.py)
HERE="$RIG_WORK/wp_l_quickrig/methods/m1_voxel"
M="$RIG_WORK/wp_l_quickrig/meshes"
OUT="${1:-$HERE/out}"; TAG="$2"
python "$HERE/score_all.py" "$OUT" "$TAG"
