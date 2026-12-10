#!/bin/bash
cd $PUPPET_WORK/kit/v4_1
for v in v3 v4 v4_1; do
  ./run_t.sh $v touch touch &
  ./run_t.sh $v pinned pinned &
done
wait
for v in v3 v4 v4_1; do
  ./run_t.sh $v keep keep &
  ./run_h.sh $v check check &
  ./run_h.sh $v fit fit --stretch both &
  ./run_h.sh $v hold hold --stretch both &
done
wait
./run_ref4.sh v3 flip_v3 t_flip.py &
./run_ref4.sh v4 flip_v4 t_flip.py &
./run_ref4.sh v4_1 flip_v4_1 t_flip.py &
./run_ref4.sh v3 gain_v3 t_gain.py &
./run_ref4.sh v4 gain_v4 t_gain.py &
./run_ref4.sh v4_1 gain_v4_1 t_gain.py &
wait
echo wave_a done
