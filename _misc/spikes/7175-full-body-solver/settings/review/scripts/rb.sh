#!/bin/bash
# usage: rb.sh <tag> <rig key> <setting> <write mode> <drags> [env assignments...]
W=/d/bfa_spikes_work/7175-settings/review; cd $W
TAG=$1; RIG=$2; SET=$3; WM=$4; DR=$5; shift 5
for e in "$@"; do export "$e"; done
export TOL_FRAME=${TOL_FRAME:-1e-5}
case $RIG in rain|mrb|doll|doll_lib) export BUILD=${BUILD:-lite};; esac
TMO=2400 scripts/bf.sh $TAG code/harness_r.py $RIG $SET $WM $(cygpath -w $W/out/wb_$TAG.json) $DR 1
