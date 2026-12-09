#!/bin/bash
cd <work>/engines/cloudrig
PL="<blender>/blender.exe"
for id in cloudrig__biped_light cloudrig__hand_realistic cloudrig__quad_dog; do
  ./run_h.sh $id results/$id.json --only A,B,C,D,E,F --plain-blender "$PL" > tmp/log_$id.txt 2>&1
done
for id in cloudrig__leg_single cloudrig__biped_light cloudrig__hand_realistic cloudrig__quad_dog; do
  ./run_rb.sh $id > tmp/rblog_$id.txt 2>&1
done
echo ALLDONE > tmp/alldone2.txt
