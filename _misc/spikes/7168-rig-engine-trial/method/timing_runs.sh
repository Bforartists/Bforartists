#!/bin/bash
# 5 rounds, files interleaved, default threads and -t 1 alternated
R=<work>/method
S=<rigs>/; O=<work>/own_recipe
cd $R
for round in 1 2 3 4 5; do
 for x in "$S/rigify__leg_single.blend|rigify__leg_single" "$O/own__leg_single.blend|own__leg_single" "$S/rigify__biped_light.blend|rigify__biped_light" "$O/own__arm.blend|own__arm"; do
  IFS='|' read f id <<< "$x"
  for t in auto t1; do
   if [ $t = t1 ]; then export BEXTRA="-t 1"; else export BEXTRA=""; fi
   ./run.sh "$f" scripts/timing_probe.py configs/$id.json out/timing__${id}__${t}__r$round.json 2>&1 | grep -E "DONE|Error|Traceback"
  done
 done
done
