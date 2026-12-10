#!/bin/bash
# runs a_pick.py over the rigs and scene variants, 3 at a time
cd $PUPPET_WORK/window/v5_7/review/scripts
jobs_=( "quad base" "tube base" "mixamo base" "cloudrig base" "arp base" "rigcreator base" "plain subsurf1" "plain subsurf2" "plain mirror" "plain mask" "plain twomesh" "plain jacket" "plain hidden_eye" "plain hidden_vp" "plain boneprop" "plain nomesh" "plain missing" "rigify subsurf1" "rigify subsurf2" )
n=0
for j in "${jobs_[@]}"; do set -- $j; bash go.sh a_pick_$1_$2 $1 a_pick.py case=$2 & n=$((n+1)); if [ $((n%3)) -eq 0 ]; then wait; fi; done; wait
