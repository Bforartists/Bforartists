#!/bin/bash
# run_ctrl.sh <label suffix> : the item 1 proof, full: 12 cameras x bones x dot/skin, plain / rigify / tentacle, new mapping and the V6.2 mapping
cd $PUPPET_WORK/window/v6_3/tests
D=$PUPPET_WORK/window/v6_3/tests/p63/ctrl63.py
for k in plain rigify tentacle; do
  if [ $k = plain ]; then R=rigs/plain_A.blend; elif [ $k = rigify ]; then R=rigs/rigify__biped_light.blend; else R=../scenes/tentacle_wall.blend; fi
  for m in new old; do
    P63_KIND=$k P63_MAP=$m bash run60.sh p63_ctrl_${k}_$m $R $D > logs/c63_${k}_$m.out 2>&1 &
  done
done
wait
echo done > logs/c63_ALLDONE
