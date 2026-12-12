#!/bin/bash
# K1: runk.sh <label> [VAR=val ...]  runs the 16 pulls on plain and Rigify (parallel) with PUPPET_TUNING=1 PUPPET_PRIORITY=1 and the given tuning variables; prints a one line result per rig
P=$PUPPET_WORK/window/v6_5/priority_limits; LB=$1; shift
for kv in "$@"; do export "$kv"; done
export PUPPET_TUNING=1 PUPPET_PRIORITY=${PUPPET_PRIORITY:-1}
bash $P/scripts/rp.sh $LB $P/code plain pull2 > $P/logs/run_$LB.p.txt &
bash $P/scripts/rp.sh $LB $P/code rigify pull2 > $P/logs/run_$LB.r.txt &
wait; cat $P/logs/run_$LB.p.txt $P/logs/run_$LB.r.txt
