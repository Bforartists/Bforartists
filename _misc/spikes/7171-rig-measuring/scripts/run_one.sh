#!/bin/bash
# usage: run_one.sh <tag> <module> <rigkey> [measure options]   e.g. run_one.sh dev measure_dev sky
W=/d/bfa_spikes_work/7171-measure
TAG=$1; MOD=$2; KEY=$3; shift 3
$W/scripts/bf.sh ${TAG}_$KEY $W/code/run_measure.py $KEY $MOD $TAG --extra=$W/tmp/extra_$KEY.json "$@"
grep -E "^DONE|Traceback|Error" $W/logs/${TAG}_$KEY.out.txt | cut -c1-250
tail -3 $W/logs/${TAG}_$KEY.err.txt | grep -i -E "error|trace" 
