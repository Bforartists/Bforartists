#!/bin/bash
# usage: run_s2.sh <label> <code dir> <plain|rigify> <S|N|E> [options]   one headless run of s2_run.py (the builder's 18 scenarios) with the kit in <code dir>; results in v5_2/results/s2_<label>_<kind>/   V52
W=$PUPPET_WORK/kit/v5_3
LBL=$1; export PUPPET_CODE=$2; K=$3; SU=$4; shift 4
if [ $K = plain ]; then RIG=$W/rigs/plain_A.blend; else RIG=$W/rigs/rigify_light.blend; fi
OD=$W/results/s2_${LBL}_$K; mkdir -p $OD
$W/scripts/run_bl.sh s2_${LBL}_${K}_$SU $RIG $W/scripts/s2_run.py $K $OD $SU "$@"
