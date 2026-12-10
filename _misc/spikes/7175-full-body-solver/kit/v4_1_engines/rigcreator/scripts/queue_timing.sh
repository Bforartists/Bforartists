#!/bin/bash
W=$PUPPET_WORK/kit/v4_1_engines/rigcreator
for i in a b c; do for v in v3 v4_1; do RC_MAP=$W/maps/rigcreator__biped_light__spine1.json $W/scripts/run_one.sh timing_${v}_$i $v cases.py rest; done; done
echo done > $W/logs/timing_done.txt
