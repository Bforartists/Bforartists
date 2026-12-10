#!/bin/bash
# v4.1 side of everything, final frozen code
cd $PUPPET_WORK/kit/v4_1
v=v4_1
M=$PUPPET_WORK/kit/v4_1/code/maps
./run_t.sh $v touchkeys touchkeys &
./run_t.sh $v repeat repeat &
./run_t.sh $v dragkeys dragkeys &
./run_t.sh $v touch touch &
./run_t.sh $v pinned pinned &
./run_t.sh $v keep keep &
./run_h.sh $v check check &
./run_h.sh $v fit fit --stretch both &
./run_h.sh $v hold hold --stretch both &
wait
./run_ref4.sh v4_1 flip_v4_1 t_flip.py &
./run_ref4.sh v4_1 gain_v4_1 t_gain.py &
PUPPET_LIVE_LENGTHS=1 PREFIX=v4_1L ./run_t.sh v4_1 touch touch &
PUPPET_LIVE_LENGTHS=1 PREFIX=v4_1L ./run_t.sh v4_1 pinned pinned &
MAP=$M/rigify__biped_light__readorg.json PREFIX=v4_1readorg ./run_h.sh v4_1 check check &
wait
echo wave_b done
