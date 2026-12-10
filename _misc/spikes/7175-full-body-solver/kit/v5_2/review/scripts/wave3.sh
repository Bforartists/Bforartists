#!/bin/bash
# tasks again (pop classification by at_goal) for v5.1, v5.2 and v5.2 + review patch pinlimb; 2 processes per rig and version
RV=$PUPPET_WORK/kit/v5_2/review; L=${1:-tasks2}
for k in plain rigify; do for v in v51 v52 pl; do
  if [ $v = pl ]; then CD=$RV/code_pinlimb; VO="ver=v52pl"; else CD=$v; VO=""; fi
  bash $RV/scripts/rr.sh ${L}_${k}_${v}_a $k $CD $RV/scripts/rv52r.py $RV/out/$L tasks only=T01,T02,T03,T04,T05,T06,T07,T08 tag=a $VO &
  bash $RV/scripts/rr.sh ${L}_${k}_${v}_b $k $CD $RV/scripts/rv52r.py $RV/out/$L tasks only=T09,T10,T11,T12,T13,T14,T15,T16 tag=b $VO &
done; done
wait
echo wave3_done $L
