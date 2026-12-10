#!/bin/bash
# wave 3: the v4 side of everything (final code). v3 results from waves 1 and 2 are kept (the v3 code did not change).
cd $PUPPET_WORK/kit/v4
M=$PUPPET_WORK/kit/v4/code/maps
./run_t.sh v4 touch touch &
./run_t.sh v4 pinned pinned &
PUPPET_LIVE_LENGTHS=1 PREFIX=v4L ./run_t.sh v4 touch touch &
PUPPET_LIVE_LENGTHS=1 PREFIX=v4L ./run_t.sh v4 pinned pinned &
./run_t.sh v4 keep keep &
./run_h.sh v4 check check &
./run_h.sh v4 fit fit --stretch both &
./run_h.sh v4 hold hold --stretch both &
./run_h.sh v4 roundtrip roundtrip --stretch both &
wait
./run_ref4.sh v4 flip_v4 t_flip.py &
PUPPET_FLIP_BASE=stale ./run_ref4.sh v4 flip_v4stale t_flip.py &
./run_ref4.sh v4 gain_v4 t_gain.py &
MAP=$M/rigify__biped_light__readorg.json PREFIX=v4readorg ./run_h.sh v4 check check &
MAP=$M/rigify__biped_light__readorg.json PREFIX=v4readorg ./run_h.sh v4 fit fit --stretch both &
MAP=$M/rigify__biped_light__orgbone_noread_test.json PREFIX=v4orgnoread ./run_h.sh v4 check check &
wait
echo wave3 done
