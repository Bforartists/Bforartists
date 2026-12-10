#!/bin/bash
# usage: run_suite.sh <label> <code dir> <outdir name> <parallel>   runs the rvp.py tests on both rigs with the kit in <code dir>   V51
W=$PUPPET_WORK/kit/v5_1
LBL=$1; export PUPPET_CODE=$2; OD=$W/out/$3; PAR=${4:-5}
mkdir -p $OD
jobs_list=()
for rig in plain rigify; do
  if [ $rig = plain ]; then BL=$W/rigs/plain_A.blend; else BL=$W/rigs/rigify_light.blend; fi
  for t in harm split pins smooth keyed diag pics; do echo "${LBL}_${rig}_$t $BL $rig $t"; done
done > $OD/jobs.txt
for s in 0.01 1 100; do echo "${LBL}_plain_scale$s $W/rigs/plain_A.blend plain scale objscale=$s tag=scale_$s" >> $OD/jobs.txt; done
cat $OD/jobs.txt | sed "s/^_/${LBL}_/" | xargs -P $PAR -L1 bash -c 'tg=$0; bl=$1; rig=$2; t=$3; shift 3; '"$W"'/scripts/run.sh $tg $bl '"$W"'/scripts/rvp.py $rig '"$OD"' $t "$@"'
