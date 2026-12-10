#!/bin/bash
# usage: battery.sh <label> <codedir> <rig>   : the review's tests + the V52 tests through the rig, in parallel processes. results in out/<label>_<rig>/, logs/<label>_<rig>_*.log
L=$1; CD=$2; K=$3; W=$PUPPET_WORK/kit/v5_2; OD=$W/out/${L}_$K
export PUPPET_CODE=$CD
j() { tg=$1; shift; bash $W/scripts/run.sh ${L}_${K}_$tg $K $W/scripts/rv51.py $OD "$@" tag=$tg > /dev/null 2>&1; }
j valley valley &
j path path &
j reach reach &
j stress stress,change &
j s8 s8n6,touch &
j long long &
j carry carry,rebase &
j w1 walk "only=hand,elbow" &
j w2 walk "only=foot,knee" &
j w3 walk "only=hips,chest" &
j w4 walk "only=head,shoulder" &
for i in 1 2 3 4 5 6; do case $i in 1) g="hand | 0,hand | 1";; 2) g="hand | 2,hand | 4";; 3) g="elbow,foot";; 4) g="knee,hips | 2,hips | 4";; 5) g="hips | 1,chest,head | ";; 6) g="head top,shoulder,clavicle";; esac
  j feel$i feel "only=$g" & done
wait
echo battery_done $L $K
