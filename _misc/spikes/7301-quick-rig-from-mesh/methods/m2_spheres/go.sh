#!/bin/bash
# usage: go.sh name1,name2 [extra run_all args]  -> run, score, draw (out\)
cd $RIG_WORK/wp_l_quickrig/methods/m2_spheres
N="$1"; shift
bash run_bfa.sh run_all.py --names "$N" "$@" 2>&1 | grep -E "tris|Error|rror:|Trace|line "
python score_all.py && python draw_pics.py ${N//,/ }
