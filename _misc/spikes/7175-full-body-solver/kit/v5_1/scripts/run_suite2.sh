#!/bin/bash
# usage: run_suite2.sh <label> <code dir> <outdir name> <parallel>   the V51 additions (rvx.py): lag, n10, pics51 on both rigs, units at three object scales   V51
W=$PUPPET_WORK/kit/v5_1
LBL=$1; export PUPPET_CODE=$2; OD=$W/out/$3; PAR=${4:-5}
mkdir -p $OD
: > $OD/jobs2.txt
for rig in plain rigify; do
  if [ $rig = plain ]; then BL=$W/rigs/plain_A.blend; else BL=$W/rigs/rigify_light.blend; fi
  for t in lag n10 pics51 pinpose; do echo "${LBL}_${rig}_$t $BL $rig $t" >> $OD/jobs2.txt; done
done
for s in 0.01 1 100; do echo "${LBL}_plain_units$s $W/rigs/plain_A.blend plain units objscale=$s tag=units_$s" >> $OD/jobs2.txt; done
cat $OD/jobs2.txt | xargs -P $PAR -L1 bash -c 'tg=$0; bl=$1; rig=$2; t=$3; shift 3; '"$W"'/scripts/run.sh $tg $bl '"$W"'/scripts/rvx.py $rig '"$OD"' $t "$@"'
