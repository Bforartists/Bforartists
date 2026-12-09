#!/bin/bash
R=<work>/method
S=<rigs>/; O=<work>/own_recipe
cd $R; export BEXTRA="-t 1"
for round in 1 2 3; do
 for x in "$S/rigify__leg_single.blend|rigify__leg_single" "$O/own__leg_single.blend|own__leg_single" "$S/rigify__biped_light.blend|rigify__biped_light" "$O/own__arm.blend|own__arm"; do
  IFS='|' read f id <<< "$x"
  if [ $round = 1 ]; then out=results_v2/$id.json; only="A,B,C,D,E"; else out=results_v2/${id}__run$round.json; only="C"; fi
  ./run.sh "$f" harness_v2.py configs/$id.json $R/$out --only $only --work $R/tmp 2>&1 | grep -E "DONE|Error|Traceback"
 done
done
echo ALLDONE
