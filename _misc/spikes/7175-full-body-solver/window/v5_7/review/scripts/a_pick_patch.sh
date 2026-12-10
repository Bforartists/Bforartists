#!/bin/bash
cd $PUPPET_WORK/window/v5_7/review/scripts
export CODE=$PUPPET_WORK/window/v5_7/review/code_patch/code
n=0
for j in "plain base" "plain hidden_eye" "plain hidden_vp" "plain missing" "mixamo base" "rigify base"; do set -- $j; bash go.sh pa_pick_$1_$2 $1 a_pick.py case=$2 out_suffix=patch & n=$((n+1)); if [ $((n%3)) -eq 0 ]; then wait; fi; done; wait
