#!/bin/bash
# all case groups, v3 and 4.1, both maps (4 processes at a time), then live_lengths on for 4.1
D=$PUPPET_WORK/kit/v4_1_engines/rigcreator/review/scripts
G=clean,loc,body,multi,scale,hips,keys,tweak
for m in spine1 tester; do
  bash $D/run.sh c_v41_$m v41 $m cases.py $G core &
  bash $D/run.sh c_v3_$m v3 $m cases.py $G core &
done
wait
PUPPET_LIVE_LENGTHS=1 bash $D/run.sh c_v41L_spine1 v41 spine1 cases.py scale,tweak,multi,clean core &
PUPPET_LIVE_LENGTHS=1 bash $D/run.sh c_v41L_tester v41 tester cases.py scale,tweak,multi,clean core &
wait
echo batch done
