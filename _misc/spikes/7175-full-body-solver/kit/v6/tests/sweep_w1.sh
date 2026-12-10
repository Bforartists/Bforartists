#!/bin/bash
# sweep_w1.sh : W1 (chest pull, hips pinned) for a few settings of the share weight and the dragged-joint hold, on three rigs
source $PUPPET_WORK/kit/v6/tests/rigs6.sh
V=$PUPPET_WORK/kit/v6; mkdir -p $V/results/sweep
for SW in 300 30 3; do for HW in 0 30 300; do
 for RG in rigify cloudrig mixamo; do
  MAPARG="map=${MP[$RG]}"
  PUPPET_TUNING=1 PUPPET_SHARE_W=$SW PUPPET_HOLD_DRAGGED_W=$HW bash $V/tests/run6.sh sw_${SW}_${HW}_$RG ${BL[$RG]} $V/code $V/tests/t_trunk6.py ${KD[$RG]} $V/results/sweep/${RG}_s${SW}_h${HW}.json mode=${MD[$RG]} $MAPARG only=W1,W3,TW,SH > /dev/null &
 done; wait
done; done
