#!/bin/bash
# keyed cases, v3 (as-bone map) and v41 (read map), one process per case
RV=$PUPPET_WORK/kit/v4_1_engines/arp/review
PAR=4
wf() { while [ "$(jobs -rp | wc -l)" -ge "$PAR" ]; do sleep 2; done; }
for c in ${CASES:-euler_fk euler_fk_lin euler_fk_const euler_ik quat quat_lin axis axis_lin partial combo nla}; do
  for v in v41 v3; do wf; bash $RV/scripts/run.sh $v k_${v}_$c t_keyed.py $c & done
done
wait; echo keyed done
