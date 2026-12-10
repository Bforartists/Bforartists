#!/bin/bash
# wave 2: v2-style steps (check, fit, hold, roundtrip), flip, gain, read-bone map; v3 and v4 side by side
cd $PUPPET_WORK/kit/v4
M=$PUPPET_WORK/kit/v4/code/maps
for v in v3 v4; do
  ./run_h.sh $v check check &
  ./run_h.sh $v fit fit --stretch both &
  wait
  ./run_h.sh $v hold hold --stretch both &
  ./run_h.sh $v roundtrip roundtrip --stretch both &
  wait
done
./run_ref4.sh v3 flip_v3 t_flip.py &
./run_ref4.sh v4 flip_v4 t_flip.py &
PUPPET_FLIP_BASE=stale ./run_ref4.sh v4 flip_v4stale t_flip.py &
wait
./run_ref4.sh v3 gain_v3 t_gain.py &
./run_ref4.sh v4 gain_v4 t_gain.py &
MAP=$M/rigify__biped_light__readorg.json PREFIX=v4readorg ./run_h.sh v4 check check &
MAP=$M/rigify__biped_light__readorg.json PREFIX=v4readorg ./run_h.sh v4 fit fit --stretch both &
wait
echo wave2 done
