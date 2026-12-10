#!/bin/bash
# the 16 animator tasks x 2 routes, both rigs, v5.1 and v5.2: 8 processes at once. results in review/out/<label>/
RV=$PUPPET_WORK/kit/v5_2/review; L=${1:-tasks}
for k in plain rigify; do for v in v51 v52; do
  bash $RV/scripts/rr.sh ${L}_${k}_${v}_a $k $v $RV/scripts/rv52r.py $RV/out/$L tasks only=T01,T02,T03,T04,T05,T06,T07,T08 tag=a "${@:2}" &
  bash $RV/scripts/rr.sh ${L}_${k}_${v}_b $k $v $RV/scripts/rv52r.py $RV/out/$L tasks only=T09,T10,T11,T12,T13,T14,T15,T16 tag=b "${@:2}" &
done; done
wait
echo wave_done $L
