#!/bin/bash
# usage: feel_wave.sh <tag> <kind> <codedir> <extra opts...>  : the 18 feel cases split over 6 processes
TG=$1; KD=$2; CD=$3; shift 3
W=$PUPPET_WORK/kit/v5_2
G=("hand|,elbow" "foot|,knee" "hips|" "chest|,head|" "head top,shoulder,clavicle" )
i=0
for g in "hand | 0,hand | 1" "hand | 2,hand | 4" "elbow,foot" "knee,hips | 2,hips | 4" "hips | 1,chest,head | " "head top,shoulder,clavicle"; do
  i=$((i+1))
  ( PUPPET_CODE=$CD PUPPET_TUNING=1 bash $W/scripts/run.sh ${TG}_$i $KD $W/scripts/rv51.py $W/out/${TG} feel "only=$g" tag=${TG}_$i "$@" > /dev/null ) &
done
wait
