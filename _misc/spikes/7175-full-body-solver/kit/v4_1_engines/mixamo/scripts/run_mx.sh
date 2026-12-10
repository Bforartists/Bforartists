#!/bin/bash
# usage: run_mx.sh <v3|v41> <tag> <map best|tester> <script.py> [args]   probe scripts (mx_*.py), results in results/<tag>/, log in logs/<tag>.log
B=$PUPPET_WORK/puppet-round
W=$B/v4_1_engines/mixamo
export WORK=$W PYTHONDONTWRITEBYTECODE=1
V=$1; TAG=$2; MAPN=$3; SCR=$4; shift 4
if [ "$V" = v3 ]; then export PUPPET_CODE=$B/v3/code; else export PUPPET_CODE=$B/v4_1/code; fi
export MX_MAP=$W/maps/mixamo_$MAPN.json MX_OUT=$W/results/$TAG MX_TMP=$W/tmp/$TAG
mkdir -p $MX_OUT $MX_TMP; export TAG
$PUPPET_CODE/run_bfa.sh $W/rig/mixamo__biped_light.blend $W/scripts/$SCR "$@" > $W/logs/$TAG.log 2>&1
echo "exit $? $TAG"
