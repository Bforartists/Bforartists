#!/bin/bash
# RK1: rk.sh <label> <code dir> <tests> [VAR=val ...]  plain and Rigify in parallel; PUPPET_TUNING/PUPPET_PRIORITY from the VAR list only (nothing set = OFF)
R=$PUPPET_WORK/window/v6_5/priority_limits/review; LB=$1; KIT=$2; TS=$3; shift 3
unset PUPPET_TUNING PUPPET_PRIORITY
for kv in "$@"; do export "$kv"; done
bash $R/scripts/rr.sh $LB $KIT plain $TS > $R/logs/run_$LB.p.txt &
bash $R/scripts/rr.sh $LB $KIT rigify $TS > $R/logs/run_$LB.r.txt &
wait; cat $R/logs/run_$LB.p.txt $R/logs/run_$LB.r.txt
